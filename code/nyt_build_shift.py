"""Build data/inputs/shift_2020_24.csv from the NYT time series: one row per snapshot with votes>0 and a reported expected-vote share.
s = eevp/100. margin = (D share - R share) among all votes counted. final_margin = last snapshot of the race (certified or last available);
margin_48h = last snapshot within 48 h after election day 24:00 UTC (the window the 2026 pipeline downloads). Rows keep eevp_source.
President is kept with office='president' but excluded from the default shift fit (the 2026 universe is House, Senate, Governor)."""
import glob, gzip, json, os, re
import pandas as pd
from common import RAW, ROOT
def party(p):
    p = (p or "").lower(); return "D" if p.startswith("dem") else "R" if p.startswith("rep") or p == "gop" else "O"
rows = []; skipped = {}
for f in sorted(glob.glob(f"{RAW}/nyt/2020/*.json.gz") + glob.glob(f"{RAW}/nyt/2024/*.json.gz")):  # never 2026: the calibration must use no 2026 result
    year = f.split("/")[-2]; name = os.path.basename(f)[:-8]; st, off = name.split("_")[0], name.split("_")[1]
    d = json.load(gzip.open(f)); pts = []
    try:
        if year == "2020":
            r = d["data"]["races"][0]; pm = {c["candidate_key"]: party(c["party_id"]) for c in r["candidates"]}
            edate = r["election_date"]
            for x in r["timeseries"]:
                if not x.get("votes") or x.get("eevp") in (None, 0): continue
                sh = {"D": 0.0, "R": 0.0}
                for k, v in x["vote_shares"].items():
                    if pm.get(k) in sh: sh[pm[k]] += v
                pts.append((x["timestamp"], x["eevp"] / 100, sh["D"] - sh["R"], x["votes"], x.get("eevp_source")))
            nD = sum(1 for v in pm.values() if v == "D"); nR = sum(1 for v in pm.values() if v == "R")
        else:
            r = d["races"][0]; edate = r["election_date"]; meta = r["candidate_metadata"]
            pm = {k: party(v["party"]["name"]) for k, v in meta.items()}
            nD = sum(1 for v in pm.values() if v == "D"); nR = sum(1 for v in pm.values() if v == "R")
            ts = list(d["timeseries"].values())[0]
            for x in ts:
                tot = x.get("total_votes") or 0
                if tot <= 0 or x.get("eevp") in (None, 0): continue
                v = {"D": 0, "R": 0}
                for c in x["candidates"]:
                    p = pm.get(c["nyt_id"])
                    if p in v: v[p] += c["votes"]["total"]
                pts.append((x["greatest_updated_at"], x["eevp"] / 100, (v["D"] - v["R"]) / tot, tot, "nyt"))
    except (KeyError, IndexError, TypeError) as e:
        skipped[name + year] = repr(e); continue
    if nD != 1 or nR != 1 or len(pts) < 3: skipped[name + year] = f"nD={nD} nR={nR} pts={len(pts)}"; continue
    df = pd.DataFrame(pts, columns=["t_utc", "s", "margin", "n_votes", "eevp_source"])
    df["t"] = pd.to_datetime(df["t_utc"], utc=True, format="ISO8601"); df = df.sort_values("t").drop_duplicates("t")
    cut = pd.Timestamp(edate, tz="UTC") + pd.Timedelta(hours=72)
    w = df[df.t <= cut]
    df["final_margin"] = df.margin.iloc[-1]; df["margin_48h"] = (w.margin.iloc[-1] if len(w) else df.margin.iloc[-1])
    df["race_id"] = f"{year}-{st}-{off}" + (f"-{name.split('_')[2]}" if len(name.split("_")) > 2 else "")
    df["year"] = int(year); df["office"] = off; df["state"] = st
    rows.append(df.drop(columns=["t"]))
out = pd.concat(rows); os.makedirs(f"{ROOT}/data/inputs", exist_ok=True)
out.to_csv(f"{ROOT}/data/inputs/shift_2020_24.csv", index=False)
json.dump(skipped, open(f"{ROOT}/data/inputs/shift_2020_24_skipped.json", "w"), indent=0)
g = out.groupby("race_id").agg(year=("year", "first"), office=("office", "first"), n=("s", "size"), smax=("s", "max"))
print(g.groupby(["year", "office"]).size().unstack(fill_value=0)); print("races", len(g), "rows", len(out), "skipped", len(skipped))
print("snapshots/race median", int(g.n.median()), "| races reaching s>=0.9:", int((g.smax >= .9).sum()))
print("eevp_source", out.eevp_source.value_counts().to_dict())
