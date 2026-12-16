"""Enumerate 2026-11-03 US House, Senate and Governor races on civicAPI, state by state."""
import json
from collections import Counter
from common import get, RAW, ROOT
B = "https://civicapi.org/api/v2"
STATES = "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
out = {}
for st in STATES:
    for et in ["General", "Statewide", "q:US House", "q:US Senate", "q:Governor"]:
        off = 0
        while True:
            flt = f"election_type={et}" if not et.startswith("q:") else "query=" + et[2:].replace(" ", "%20")
            u = f"{B}/race/search?startDate=2026-11-03&endDate=2026-11-04&country=US&province={st}&{flt}&limit=100&offset={off}"
            d = json.loads(get(u, f"{RAW}/civicapi/search/{st}_{et.replace(':','_').replace(' ','')}_{off}.json"))
            for r in d["races"]: out[r["id"]] = r
            off += d.get("limit", 100)
            if off >= d["count"] or not d["races"]: break
fed = {k: r for k, r in out.items() if r["type"] in ("US Senate", "Governor") or r["type"].startswith("US House") or r["type"] == "House of Representatives"}
json.dump(out, open(f"{ROOT}/data/derived/civicapi_all_races_2026-11-03.json", "w"))
json.dump(fed, open(f"{ROOT}/data/derived/civicapi_congress_gov_races.json", "w"))
print(len(out), len(fed)); print(Counter(r["type"] for r in out.values()).most_common(12))
print(Counter(r["type"] for r in fed.values()))
