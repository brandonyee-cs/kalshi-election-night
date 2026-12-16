"""Expected-vote share (eevp) for the 2026 races from NYT feeds, keyed to civicAPI race ids via data/derived/race_map.json style keys
(office, state, district). Writes data/derived/nyt_eevp_2026.parquet: race_id, t (NYT update time), eevp (0 to 1).
Used only as the share-counted input s, the same definition as the 2020-24 shift table. Candidate votes and outcomes are not read."""
import glob, gzip, json, os, re
import pandas as pd
from common import RAW, ROOT
from match_races import ST, civ  # reuses the state-name table and civicAPI race list
ab = {k.lower().replace(" ", "-"): v for k, v in ST.items()}
key2id = {}
for rid, r in civ.items():
    n = r["election_name"]; st = r["province"]
    if r["type"] == "House of Representatives":
        m = re.search(r"House (\d+)$|House (At-Large|At Large)$", n); d = (m.group(1).zfill(2) if m and m.group(1) else "AL") if m else None; key = ("H", st, d)
    elif r["type"] == "US Senate": key = ("S", st, "special" if "Special" in n else None)
    else: key = ("G", st, None)
    key2id[key] = int(rid)
rows = []; unmatched = []
for f in sorted(glob.glob(f"{RAW}/nyt/2026/*.json.gz")):
    name = os.path.basename(f)[:-8].split("_"); st = ab[name[0]]
    d = json.load(gzip.open(f))
    for r in d["races"]:
        kind = {"house": "H", "senate": "S", "governor": "G"}[name[1]]
        nid = r["nyt_id"]
        if kind == "H": key = ("H", st, "AL" if r.get("seat_number") in (None, 0) and "At-Large" in str(r.get("seat_description", "")) else str(name[2]).zfill(2))
        elif kind == "S": key = ("S", st, "special" if "-S-" in nid and "special" in str(r.get("title", "")).lower() or "Special" in str(r.get("seat_description", "")) else None)
        else: key = ("G", st, None)
        rid = key2id.get(key)
        if rid is None: unmatched.append((os.path.basename(f), nid)); continue
        ts = d["timeseries"].get(nid) or list(d["timeseries"].values())[0]
        for x in ts:
            if x.get("eevp") is None: continue
            rows.append((rid, x["greatest_updated_at"], x["eevp"] / 100))
df = pd.DataFrame(rows, columns=["race_id", "t", "eevp"]); df["t"] = pd.to_datetime(df["t"], utc=True, format="ISO8601")
df = df.sort_values(["race_id", "t"]).drop_duplicates(["race_id", "t"]); df.to_parquet(f"{ROOT}/data/derived/nyt_eevp_2026.parquet")
print("races", df.race_id.nunique(), "rows", len(df), "unmatched files", len(unmatched), unmatched[:6])
