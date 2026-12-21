"""Shared helpers: cached, polite HTTP with retries. Standard library only."""
import hashlib, json, os, time, urllib.parse, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
PROCESSED = os.path.join(ROOT, "data", "processed")
CACHE = os.path.join(ROOT, "data", ".cache")
UA = "DiveExplorerDataCollector/0.1 (open-data research script)"
for d in (RAW, PROCESSED, CACHE):
    os.makedirs(d, exist_ok=True)

_last = {}

def get_json(url, params=None, data=None, delay=1.0, retries=4, cache=True, headers=None):
    """GET (or POST form `data`) JSON with on-disk cache, per-host rate limit and backoff."""
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    body = urllib.parse.urlencode(data).encode() if data else None
    key = hashlib.sha1((url + (body.decode() if body else "")).encode()).hexdigest()
    path = os.path.join(CACHE, key + ".json")
    if cache and os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    host = urllib.parse.urlparse(url).netloc
    for attempt in range(retries):
        wait = _last.get(host, 0) + delay - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        req = urllib.request.Request(url, data=body, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                out = json.loads(r.read().decode("utf-8"))
            if cache:
                with open(path, "w") as f:
                    json.dump(out, f)
            return out
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(5 * 2 ** attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if attempt < retries - 1:
                time.sleep(5 * 2 ** attempt)
                continue
            raise

def save_json(obj, *parts, compact=False):
    path = os.path.join(*parts)
    with open(path, "w") as f:
        if compact:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(obj, f, ensure_ascii=False, indent=1)
    print("wrote", os.path.relpath(path, ROOT), f"({len(obj) if hasattr(obj, '__len__') else ''} items)")
    return path

def load_json(*parts):
    with open(os.path.join(*parts)) as f:
        return json.load(f)
