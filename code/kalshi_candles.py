"""One-minute Kalshi candlesticks (yes bid/ask/price OHLC) per winner market, from 2 h before the
race's poll close to the market's close (capped at 48 h after poll close). Raw JSON as served.
Kalshi prices are for analysis only and are not to be redistributed (consent pending, see docs/CONSENT.md)."""
import json, os, datetime as dt
from common import get, RAW, ROOT
K = "https://api.elections.kalshi.com/trade-api/v2"
rmap = json.load(open(f"{ROOT}/data/derived/race_map.json"))
kal = {e["event_ticker"]: e for e in json.load(open(f"{ROOT}/data/derived/kalshi_events_2026_federal_gov.json"))}
def p(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
n = 0
for k, v in rmap.items():
    rid = v["civicapi_ids"][0]
    mp = f"{RAW}/civicapi/race/{rid}.json"
    if not os.path.exists(mp): continue  # polls_close comes from the civicAPI race file (downloaded by civicapi_snapshots.py)
    close = p(json.load(open(mp))["polls_close"])
    for et in v["kalshi_events"]:
        e = kal[et]; series = e["series_ticker"]
        for m in e["markets"]:
            end = min(p(m["close_time"]), close + dt.timedelta(hours=48))
            a, b = int((close - dt.timedelta(hours=2)).timestamp()), int(end.timestamp()) + 60
            u = f"{K}/series/{series}/markets/{m['ticker']}/candlesticks?start_ts={a}&end_ts={b}&period_interval=1"
            get(u, f"{RAW}/kalshi/candles/{m['ticker']}.json"); n += 1
    if n % 50 == 0: print(n, flush=True)
print("done", n)
