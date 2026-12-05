# Raw data sources

## openFDA drug labels
- API: https://api.fda.gov/drug/label.json (no key; limits without a key: 240 requests/minute, 1,000/day per IP).
- Fetched by `scripts/openfda.py`; every raw response cached in `data/raw/openfda/` (git-ignored, re-downloadable).
- Licence: openFDA data is public domain (US government work, CC0); see https://open.fda.gov/license/.
- First fetch: 5 Dec 2026.

## NLEM 2022 (India)
- To be added in Phase 1 (source URL, date, terms).
