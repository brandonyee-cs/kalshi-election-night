"""Shared helpers: polite cached HTTP with a fetch log. Raw bytes are saved
exactly as received together with the local fetch time, because civicAPI
snapshot times are part of the identification (see docs/PLAN.md)."""
import hashlib, json, os, time, urllib.request, urllib.error, datetime as dt

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAW = os.path.join(ROOT, "data", "raw")
UA = os.environ.get("ELECTION_NIGHT_UA", "election-night-research/0.1")
_last = {}

def utcnow():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def get(url, cache_path, min_gap=0.35, retries=5):
    """GET url, cache body at cache_path (skip if present). Per-host gap in seconds."""
    if os.path.exists(cache_path) and os.path.getsize(cache_path) > 0:
        return open(cache_path, "rb").read()
    host = url.split("/")[2]
    for k in range(retries):
        wait = _last.get(host, 0) + min_gap - time.time()
        if wait > 0: time.sleep(wait)
        _last[host] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            tmp = cache_path + ".tmp"
            open(tmp, "wb").write(body); os.replace(tmp, cache_path)
            with open(os.path.join(RAW, "fetch_log.jsonl"), "a") as f:
                f.write(json.dumps({"url": url, "path": os.path.relpath(cache_path, ROOT),
                    "fetched_at": utcnow(), "sha256": hashlib.sha256(body).hexdigest(),
                    "bytes": len(body)}) + "\n")
            return body
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 ** k)
        except Exception:
            time.sleep(2 ** k)
    raise RuntimeError("failed: " + url)
