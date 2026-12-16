"""Download civicAPI county-level history snapshots for each race from 30 min before poll close
to 48 h after, stored gzip'd exactly as served, with local fetch time in data/raw/fetch_log.jsonl.
Resumable: existing files are skipped."""
import gzip, json, os, sys, hashlib, datetime as dt
from common import get, RAW, ROOT, utcnow
import common
B = "https://civicapi.org/api/v2"
races = json.load(open(f"{ROOT}/data/derived/civicapi_congress_gov_races.json"))
def p(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
def fetch_gz(url, path):
    if os.path.exists(path): return True
    tmp = path + ".raw"
    b = get(url, tmp)
    if b is None: return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with gzip.open(path, "wb") as f: f.write(b)
    os.remove(tmp); return True
shard, nsh = int(sys.argv[1]), int(sys.argv[2])  # this process handles races with index % nsh == shard
n = 0
for i, (rid, r) in enumerate(sorted(races.items(), key=lambda kv: int(kv[0]))):
    if i % nsh != shard: continue
    hist = get(f"{B}/race/{rid}/history", f"{RAW}/civicapi/history/{rid}.json")
    if hist is None: print("no history", rid); continue
    ts = sorted(json.loads(hist)["timestamps"])
    meta = json.loads(get(f"{B}/race/{rid}", f"{RAW}/civicapi/race/{rid}.json"))
    close = p(meta["polls_close"])
    lo, hi = close - dt.timedelta(minutes=30), close + dt.timedelta(hours=48)
    keep = [t for t in ts if lo <= p(t) <= hi]
    for t in keep:
        fetch_gz(f"{B}/race/{rid}/history/{t}", f"{RAW}/civicapi/snap/{rid}/{t}.json.gz")
    n += 1
    print(rid, r["election_name"], len(keep), "of", len(ts), flush=True)
