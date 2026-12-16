"""Turn raw civicAPI snapshots into (a) a statewide/district time series and (b) a county-level long table.
D and R vote totals are summed over candidates by party label; everything else is 'other'.
timestamp = civicAPI save time (the 'snapshot time'); last_updated is kept as a check."""
import glob, gzip, json, os, sys
import pandas as pd
from common import RAW, ROOT
def party(p):
    p = (p or "").lower()
    return "D" if p.startswith("democrat") else "R" if p.startswith("republic") else "O"
def parse_race(rid):
    rows, crows = [], []
    for f in sorted(glob.glob(f"{RAW}/civicapi/snap/{rid}/*.json.gz")):
        d = json.load(gzip.open(f)); x = d["data"]; t = d["timestamp"]
        tot = {"D": 0, "R": 0, "O": 0}
        for c in x["candidates"]: tot[party(c.get("party"))] += c.get("votes") or 0
        rows.append(dict(race_id=int(rid), t=t, last_updated=x["last_updated"], pct_reporting=x["percent_reporting"],
                         D=tot["D"], R=tot["R"], O=tot["O"], called_at=x.get("called_at")))
        for k, reg in (x.get("region_results") or {}).items():
            ct = {"D": 0, "R": 0, "O": 0}
            for c in reg["candidates"]: ct[party(c.get("party"))] += c.get("votes") or 0
            crows.append(dict(race_id=int(rid), t=t, county=k, fips=reg.get("fips"), pct_reporting=reg.get("percent_reporting"), D=ct["D"], R=ct["R"], O=ct["O"]))
    s = pd.DataFrame(rows); c = pd.DataFrame(crows)
    for df in (s, c):
        if len(df): df["t"] = pd.to_datetime(df["t"], utc=True)
    if len(s): s["last_updated"] = pd.to_datetime(s["last_updated"], utc=True)
    return s, c
if __name__ == "__main__":
    ids = sys.argv[1:] or sorted(os.listdir(f"{RAW}/civicapi/snap"), key=int)
    S, C = [], []
    for rid in ids:
        s, c = parse_race(rid); S.append(s); C.append(c)
    pd.concat(S).to_parquet(f"{ROOT}/data/derived/state_series.parquet")
    pd.concat(C).to_parquet(f"{ROOT}/data/derived/county_series.parquet")
    print(sum(len(s) for s in S), sum(len(c) for c in C))
