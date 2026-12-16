"""Load Kalshi 1-minute candles into a per-race D-win price series (midpoint of yes bid and ask closes)."""
import glob, json, os
import pandas as pd
from common import RAW, ROOT
def load_market(ticker, cap=0.06):
    """Midpoint of yes bid and ask closes; a minute with spread above cap keeps the last midpoint with spread <= cap (cap=9 keeps every midpoint)."""
    f = f"{RAW}/kalshi/candles/{ticker}.json"
    if not os.path.exists(f): return None
    cs = json.load(open(f)).get("candlesticks", [])
    rows = []
    for c in cs:
        try:
            b = float(c["yes_bid"]["close_dollars"]); a = float(c["yes_ask"]["close_dollars"])
        except (KeyError, TypeError, ValueError): continue
        rows.append((pd.to_datetime(c["end_period_ts"], unit="s", utc=True), (a + b) / 2, a - b))
    if not rows: return None
    df = pd.DataFrame(rows, columns=["t", "p", "spread"]).sort_values("t").reset_index(drop=True)
    df = df[df.spread.round(4) <= cap + 1e-9].reset_index(drop=True)  # amendment v1.1: float spreads such as 0.17-0.11 exceeded 0.06 by 5e-18
    return df if len(df) else None
def race_markets():
    """Return {civic_race_id: dict(ticker_D, result_D, ticker_R, result_R, close_time)}."""
    rmap = json.load(open(f"{ROOT}/data/derived/race_map.json"))
    kal = {e["event_ticker"]: e for e in json.load(open(f"{ROOT}/data/derived/kalshi_events_2026_federal_gov.json"))}
    out = {}
    for v in rmap.values():
        for et in v["kalshi_events"]:
            mk = {m["ticker"].rsplit("-", 1)[1]: m for m in kal[et]["markets"]}
            if "D" not in mk or "R" not in mk: continue
            out[int(v["civicapi_ids"][0])] = dict(event=et, key=v["key"], tD=mk["D"]["ticker"], resD=mk["D"].get("result"),
                                             tR=mk["R"]["ticker"], resR=mk["R"].get("result"), close=mk["D"]["close_time"])
    return out
