"""A18.1: fetch Kalshi trade prints for the D-winner market of every race with a market and a winner.
GET https://api.elections.kalshi.com/trade-api/v2/markets/trades?ticker&min_ts&max_ts&limit=1000&cursor (public, no credentials).
Window: polls_close - 2h to min(market close, polls_close + 48h). Raw page bodies are saved as served in data/raw/kalshi/trades/<ticker>.json.gz
(gitignored; Kalshi data, not redistributed). Resumable. >= 0.25 s between requests, <= 40,000 requests, 4xx refusal (not 429) stops that market and is logged;
429 is waited out per x-ratelimit-reset / Retry-After, at most 5 retries per request."""
import gzip, json, os, sys, time, urllib.request, urllib.error, urllib.parse
import pandas as pd
from common import RAW, ROOT, utcnow
from kalshi_prices import race_markets
UA = "election-night-research/0.1"; BASE = "https://api.elections.kalshi.com/trade-api/v2/markets/trades"; GAP = 0.3; CAP = 40000
OUT = f"{RAW}/kalshi/trades"; os.makedirs(OUT, exist_ok=True); REF = f"{OUT}/_refusals.jsonl"; LOG = f"{OUT}/_requests.jsonl"
n_req = 0; last = 0.0
def req(params):
    global n_req, last
    url = BASE + "?" + urllib.parse.urlencode(params)
    for k in range(6):
        w = last + GAP - time.time()
        if w > 0: time.sleep(w)
        last = time.time(); n_req += 1
        if n_req > CAP: raise SystemExit("request cap reached")
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                return r.status, r.read().decode("utf-8"), dict(r.headers)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace"); h = dict(e.headers)
            if e.code == 429 and k < 5:
                time.sleep(max(float(h.get("Retry-After", h.get("x-ratelimit-reset", 1)) or 1), 1) * (k + 1)); continue
            return e.code, body, h
        except Exception:
            time.sleep(2 ** k)
    return None, "", {}
def main():
    rm = race_markets(); cov = pd.read_csv(f"{ROOT}/data/derived/coverage.csv"); rids = [int(r) for r in cov[cov.has_market & cov.winner.notna()].race_id]
    todo = []
    for rid in rids:
        if rid not in rm: continue
        meta = json.load(open(f"{RAW}/civicapi/race/{rid}.json")); pc = pd.Timestamp(meta["polls_close"]); mc = pd.Timestamp(rm[rid]["close"])
        lo = pc - pd.Timedelta(hours=2); hi = min(mc, pc + pd.Timedelta(hours=48)); todo.append((rid, rm[rid]["tD"], int(lo.timestamp()), int(hi.timestamp())))
    print("markets", len(todo), flush=True); done = 0
    for rid, tk, lo, hi in todo:
        f = f"{OUT}/{tk}.json.gz"
        if os.path.exists(f): done += 1; continue
        pages, cursor, ok, ts0 = [], "", True, utcnow()
        while True:
            p = dict(ticker=tk, min_ts=lo, max_ts=hi, limit=1000)
            if cursor: p["cursor"] = cursor
            code, body, h = req(p)
            with open(LOG, "a") as lg: lg.write(json.dumps(dict(ticker=tk, status=code, at=utcnow(), bytes=len(body), cursor=bool(cursor))) + "\n")
            if code != 200:
                with open(REF, "a") as rf: rf.write(json.dumps(dict(ticker=tk, status=code, body=body[:500], at=utcnow())) + "\n")
                ok = False; break
            pages.append(body); cursor = json.loads(body).get("cursor") or ""
            if not cursor: break
        if ok:
            tmp = f + ".tmp"
            with gzip.open(tmp, "wt") as g: json.dump(dict(ticker=tk, race_id=rid, min_ts=lo, max_ts=hi, fetched_at=ts0, pages=pages), g)
            os.replace(tmp, f)
        done += 1
        if done % 25 == 0: print(done, len(todo), "requests", n_req, flush=True)
    print("finished; requests this run", n_req)
main()
