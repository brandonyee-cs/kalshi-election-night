"""Join civicAPI races to Kalshi winner events by (office, state, district). Writes data/derived/race_map.json
and a coverage report. Kalshi ticker/title are parsed, not guessed: unmatched rows are listed, never forced."""
import json, re, collections
from common import ROOT
ST = {'Alabama':'AL','Alaska':'AK','Arizona':'AZ','Arkansas':'AR','California':'CA','Colorado':'CO','Connecticut':'CT','Delaware':'DE','Florida':'FL','Georgia':'GA','Hawaii':'HI','Idaho':'ID','Illinois':'IL','Indiana':'IN','Iowa':'IA','Kansas':'KS','Kentucky':'KY','Louisiana':'LA','Maine':'ME','Maryland':'MD','Massachusetts':'MA','Michigan':'MI','Minnesota':'MN','Mississippi':'MS','Missouri':'MO','Montana':'MT','Nebraska':'NE','Nevada':'NV','New Hampshire':'NH','New Jersey':'NJ','New Mexico':'NM','New York':'NY','North Carolina':'NC','North Dakota':'ND','Ohio':'OH','Oklahoma':'OK','Oregon':'OR','Pennsylvania':'PA','Rhode Island':'RI','South Carolina':'SC','South Dakota':'SD','Tennessee':'TN','Texas':'TX','Utah':'UT','Vermont':'VT','Virginia':'VA','Washington':'WA','West Virginia':'WV','Wisconsin':'WI','Wyoming':'WY'}
civ = json.load(open(f"{ROOT}/data/derived/civicapi_congress_gov_races.json"))
kal = json.load(open(f"{ROOT}/data/derived/kalshi_events_2026_federal_gov.json"))
ckey = {}
for rid, r in civ.items():
    n = r["election_name"]; st = r["province"]
    if r["type"] == "House of Representatives":
        m = re.search(r"House (\d+)$|House (At-Large|At Large)$", n)
        d = (m.group(1).zfill(2) if m and m.group(1) else "AL") if m else None
        key = ("H", st, d)
    elif r["type"] == "US Senate": key = ("S", st, None if "Special" not in n else "special")
    else: key = ("G", st, None)
    ckey.setdefault(key, []).append(rid)
kkey = {}
for e in kal:
    t, ti = e["event_ticker"], e["title"]
    m = re.match(r"^([A-Z]{2})-(\d{2}|AL) House winner\?", ti)
    if m: kkey.setdefault(("H", m.group(1), m.group(2)), []).append(e); continue
    m = re.match(r"^(.+?) Governor winner\?$", ti)
    if m and m.group(1) in ST and "Lieutenant" not in ti: kkey.setdefault(("G", ST[m.group(1)], None), []).append(e); continue
    m = re.match(r"^(.+?) Senate (race|winner)\?", ti)
    if m and m.group(1) in ST:
        sp = bool(re.match(r"^SENATE(OH|FL)S-26$", t))
        kkey.setdefault(("S", ST[m.group(1)], "special" if sp else None), []).append(e); continue
out, unm_c, dup = {}, [], []
for k, rids in ckey.items():
    if k in kkey:
        ev = kkey[k]
        if len(ev) > 1: dup.append((k, [e["event_ticker"] for e in ev]))
        out[",".join(map(str, rids))] = {"key": k, "civicapi_ids": rids, "kalshi_events": [e["event_ticker"] for e in ev]}
    else: unm_c.append(k)
unm_k = [k for k in kkey if k not in ckey]
json.dump(out, open(f"{ROOT}/data/derived/race_map.json", "w"), indent=1)
c = collections.Counter(k[0] for k in ckey); m = collections.Counter(v["key"][0] for v in out.values())
print("civicAPI races", dict(c), "matched", dict(m))
print("civicAPI without Kalshi:", collections.Counter(k[0] for k in unm_c))
print("Kalshi without civicAPI:", unm_k[:30], len(unm_k)); print("dup:", dup[:10])
print([k for k in unm_c if k[0] != "H"])
