"""Build the county-level priors for the informed benchmark from the already-downloaded NYT 2024 files (no new fetches).
Writes data/derived/informed/:
  nyt24_county.parquet   one row per (office, state, district, county fips): 2024 D, R, total votes of that race in the county
                         (House rows are the district's portion of the county), plus for President the 2020 presidential D, R, total.
Townships (New England) are kept as rows with level="township"; `fips` is the county fips. Level 'state' rows are dropped.
Never reads 2026 files."""
import glob, gzip, json, os
import pandas as pd
from common import RAW, ROOT
OUT = f"{ROOT}/data/derived/informed"; os.makedirs(OUT, exist_ok=True)
OFF = {"president": "P", "senate": "S", "governor": "G", "house": "H"}
def party(p):
    p = (p or "").lower(); return "D" if p.startswith("dem") else "R" if p.startswith("rep") else "O"
rows = []
for f in sorted(glob.glob(f"{RAW}/nyt/2024/*.json.gz")):
    name = os.path.basename(f)[:-8].split("_"); st, off = name[0], name[1]; dist = name[2] if len(name) > 2 else None
    r = json.load(gzip.open(f))["races"][0]; pm = {k: party((v.get("party") or {}).get("name")) for k, v in r["candidate_metadata"].items()}
    if sum(v == "D" for v in pm.values()) != 1 or sum(v == "R" for v in pm.values()) != 1: continue  # uncontested or no single D and R
    post = [u["state_postal"] for u in r["reporting_units"] if u["level"] == "state"][0]
    for u in r["reporting_units"]:
        if u["level"] == "state" or not u.get("fips_county") or u["fips_county"] == "000": continue
        v = {"D": 0, "R": 0, "O": 0}
        for c in u["candidates"]: v[pm.get(c["nyt_id"], "O")] += c["votes"]["total"]
        h = u.get("historical_2020_pres") or {}
        v20 = h.get("votes") or 0
        rows.append(dict(office=OFF[off], state=st, postal=post, district=dist, fips=u["fips_state"] + u["fips_county"], name=u["name"], level=u["level"], D=v["D"], R=v["R"], tot=u["total_votes"] or sum(v.values()),
                         D20=v20 * (h.get("pct_dem") or 0) / 100, R20=v20 * (h.get("pct_rep") or 0) / 100, tot20=v20))
d = pd.DataFrame(rows)
# unit-level rows kept (townships carry their county fips in `fips` and their name in `name`); aggregation to county happens at use time
d.to_parquet(f"{OUT}/nyt24_county.parquet")
print(d.groupby(["office","level"]).size().to_dict(), "race files", d.groupby(["office", "state", "district"], dropna=False).ngroups)
