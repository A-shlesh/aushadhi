"""Fetch drug labels from the openFDA drug label API, caching every raw response (stdlib only).

  python -I scripts/openfda.py acetaminophen metformin     # prints label count + sections per name

Cache: data/raw/openfda/<url sha1>.json.gz (Phase 0 files: .json), git-ignored, re-downloadable.
No API key: openFDA allows 240 requests/minute and 1,000/day per IP without one; we sleep between calls.
"""
import gzip
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RAW  # noqa: E402

API = "https://api.fda.gov/drug/label.json"
CACHE = os.path.join(RAW, "openfda")
PAUSE = 0.4  # seconds between live requests
_last = [0.0]


def _get(params):
    """Parsed JSON for one API call (from cache if present). openFDA's 404 "no matches" -> {"results": []}."""
    url = API + "?" + urllib.parse.urlencode(params)
    os.makedirs(CACHE, exist_ok=True)
    key = hashlib.sha1(url.encode()).hexdigest()
    old, path = os.path.join(CACHE, key + ".json"), os.path.join(CACHE, key + ".json.gz")
    if os.path.exists(old):
        with open(old, encoding="utf-8") as f:
            return json.load(f)["response"]
    if os.path.exists(path):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)["response"]
    wait = PAUSE - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                data = json.loads(r.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:  # openFDA answers "no matches" with 404
                data = {"results": []}
                break
            if e.code == 429 or e.code >= 500:
                time.sleep(5 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (attempt + 1))
    else:
        raise RuntimeError(f"openFDA failed: {url}")
    _last[0] = time.time()
    STATS["live"] += 1
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump({"url": url, "fetched": time.strftime("%Y-%m-%d %H:%M"), "response": data}, f, ensure_ascii=False)
    return data


STATS = {"live": 0}


def query(search, limit=100, skip=0, sort=None):
    """Labels for one search expression."""
    params = {"search": search, "limit": str(limit)}
    if skip:
        params["skip"] = str(skip)
    if sort:
        params["sort"] = sort
    return _get(params)


def count_terms(search, field="openfda.generic_name.exact", limit=100):
    """[(term, count)] of `field` over labels matching `search` (one small call)."""
    res = _get({"search": search, "count": field, "limit": str(limit)}).get("results", [])
    return [(r["term"], r["count"]) for r in res]


def labels_exact(generic_name, limit=50):
    """Newest `limit` labels whose openfda.generic_name is exactly `generic_name` (case-insensitive)."""
    q = generic_name.upper().replace('"', "")
    return query(f'openfda.generic_name.exact:"{q}"', limit=limit, sort="effective_time:desc").get("results", [])


def labels_for_generic(name, limit=100):
    """All labels whose openfda.generic_name matches `name` exactly (case-insensitive phrase match)."""
    res = query(f'openfda.generic_name:"{name}"', limit=limit).get("results", [])
    want = name.lower()
    return [r for r in res if any(g.lower() == want for g in r.get("openfda", {}).get("generic_name", []))]


if __name__ == "__main__":
    for n in sys.argv[1:]:
        labs = labels_for_generic(n)
        print(n, len(labs))
        for lab in labs[:3]:
            o = lab.get("openfda", {})
            print("  ", lab.get("set_id"), lab.get("effective_time"), o.get("route"), o.get("product_type"),
                  sorted(k for k in lab if isinstance(lab[k], list) and k != "openfda")[:12])
