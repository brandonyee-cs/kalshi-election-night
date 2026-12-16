"""Shared inputs for the post-review speed analyses (amendment A9): NYT candidate-vote series by civicAPI race id, civicAPI statewide series, the Table 1 snapshot panel.
Read-only; no Table 1 file is written. Fractions are statewide D+R divided by the source's last value (running maximum)."""
import glob, gzip, json, os, re
import numpy as np, pandas as pd
from common import RAW, ROOT
from match_races import ST, civ
ab = {k.lower().replace(" ", "-"): v for k, v in ST.items()}
def _key2id():
    k2 = {}
    for rid, r in civ.items():
        n = r["election_name"]; st = r["province"]
        if r["type"] == "House of Representatives":
            m = re.search(r"House (\d+)$|House (At-Large|At Large)$", n); d = (m.group(1).zfill(2) if m and m.group(1) else "AL") if m else None; key = ("H", st, d)
        elif r["type"] == "US Senate": key = ("S", st, "special" if "Special" in n else None)
        else: key = ("G", st, None)
        k2[key] = int(rid)
    return k2
def nyt_votes():
    """DataFrame race_id, t, D, R, eevp (NYT greatest_updated_at; D and R are the Democratic and Republican candidates' total votes). Same race-key logic as nyt2026_s.py."""
    key2id = _key2id(); rows = []
    for f in sorted(glob.glob(f"{RAW}/nyt/2026/*.json.gz")):
        name = os.path.basename(f)[:-8].split("_"); st = ab[name[0]]; d = json.load(gzip.open(f))
        for r in d["races"]:
            kind = {"house": "H", "senate": "S", "governor": "G"}[name[1]]; nid = r["nyt_id"]
            if kind == "H": key = ("H", st, "AL" if r.get("seat_number") in (None, 0) and "At-Large" in str(r.get("seat_description", "")) else str(name[2]).zfill(2))
            elif kind == "S": key = ("S", st, "special" if "-S-" in nid and "special" in str(r.get("title", "")).lower() or "Special" in str(r.get("seat_description", "")) else None)
            else: key = ("G", st, None)
            rid = key2id.get(key)
            if rid is None: continue
            party = {c: (v.get("party") or {}).get("nyt_id") for c, v in (r.get("candidate_metadata") or {}).items()}
            ts = d["timeseries"].get(nid) or list(d["timeseries"].values())[0]
            for x in ts:
                dv = sum(c["votes"]["total"] for c in x.get("candidates", []) if party.get(c["nyt_id"]) == "DEM")
                rv = sum(c["votes"]["total"] for c in x.get("candidates", []) if party.get(c["nyt_id"]) == "GOP")
                rows.append((rid, x["greatest_updated_at"], dv, rv, None if x.get("eevp") is None else x["eevp"] / 100, x.get("total_votes")))
    df = pd.DataFrame(rows, columns=["race_id", "t", "D", "R", "eevp", "total"]); df["t"] = pd.to_datetime(df["t"], utc=True, format="ISO8601")
    return df.sort_values(["race_id", "t"]).drop_duplicates(["race_id", "t"]).reset_index(drop=True)
def frac(v):
    """running-maximum fraction of the last running-maximum value"""
    c = np.maximum.accumulate(np.asarray(v, float)); return c / c[-1] if c[-1] > 0 else c * 0
def civic_state():
    S = pd.read_parquet(f"{ROOT}/data/derived/state_series.parquet").sort_values(["race_id", "t"]); S["DR"] = S.D + S.R; return S
def panel():
    return pd.read_csv(f"{ROOT}/data/derived/scoring_civicapi/snapshots.csv", parse_dates=["t", "prev_t"], date_format="ISO8601")
def state_of(race_ids):
    return {int(r): civ[str(r)]["province"] if str(r) in civ else civ[r]["province"] for r in race_ids}
def office_of(rid):
    r = civ.get(str(rid)) or civ.get(rid); return {"House of Representatives": "H", "US Senate": "S"}.get(r["type"], "G")
