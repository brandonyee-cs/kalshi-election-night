"""Enumerate Kalshi events whose markets closed 2026-11-03..2026-11-10 (settled), keep House/Senate/Governor winner events.
Raw pages saved as served."""
import json, re, sys
from common import get, RAW, ROOT
K = "https://api.elections.kalshi.com/trade-api/v2"
import datetime as dt
lo = int(dt.datetime(2026,11,3,tzinfo=dt.timezone.utc).timestamp()); hi = int(dt.datetime(2026,11,12,tzinfo=dt.timezone.utc).timestamp())
cur, page, events = "", 0, []
while True:
    u = f"{K}/events?with_nested_markets=true&status=settled&min_close_ts={lo}&limit=200" + (f"&cursor={cur}" if cur else "")
    d = json.loads(get(u, f"{RAW}/kalshi/events/page_{page:03d}.json"))
    events += d["events"]; cur = d.get("cursor", ""); page += 1
    print(page, len(events), flush=True)
    if not cur or not d["events"] or page > 400: break
json.dump(events, open(f"{ROOT}/data/derived/kalshi_events_raw_index.json", "w"))
