"""Download NYT election-night race time series for 2020 and 2024 (President, Senate, Governor, House) for the shift table.
Usage: python3 nyt_fetch.py 2020|2024|2026. Raw JSON saved gzip'd as served; 404 is recorded as absent (data/raw/nyt/<year>/absent.txt)."""
import gzip, os, sys
from common import get, RAW
Y = sys.argv[1]
N = "https://static01.nyt.com/elections-assets"
S = "alabama alaska arizona arkansas california colorado connecticut delaware florida georgia hawaii idaho illinois indiana iowa kansas kentucky louisiana maine maryland massachusetts michigan minnesota mississippi missouri montana nebraska nevada new-hampshire new-jersey new-mexico new-york north-carolina north-dakota ohio oklahoma oregon pennsylvania rhode-island south-carolina south-dakota tennessee texas utah vermont virginia washington west-virginia wisconsin wyoming".split()
def url(st, off, n=None):
    if Y == "2020":
        o = {"president": "president", "senate": "senate", "governor": "governor", "house": f"house/{n}"}[off]
        return f"{N}/2020/data/api/2020-11-03/race-page/{st}/{o}.json"
    o = {"president": "president", "senate": "us-senate", "governor": "governor", "house": f"us-house-{n}"}[off]
    return f"{N}/pages/data/{Y}-11-0{5 if Y == '2024' else 3}/results-{st}-{o}.json"
out = f"{RAW}/nyt/{Y}"; os.makedirs(out, exist_ok=True)
absent = open(f"{out}/absent.txt", "a")
def fetch(st, off, n=None):
    name = f"{st}_{off}{'' if n is None else '_' + str(n)}"; p = f"{out}/{name}.json.gz"
    if os.path.exists(p): return True
    b = get(url(st, off, n), p + ".raw", min_gap=0.4)
    if b is None or len(b) < 1000: absent.write(name + "\n"); absent.flush(); return False
    with gzip.open(p, "wb") as f: f.write(b)
    os.remove(p + ".raw"); return True
for st in S:
    for off in (["senate", "governor"] if Y == "2026" else ["president", "senate", "governor"]): fetch(st, off)
    n = 1
    while n < 55 and fetch(st, "house", n): n += 1
    print(st, flush=True)
