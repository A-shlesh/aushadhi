# Raw data sources

## openFDA drug labels
- API: https://api.fda.gov/drug/label.json (no key; limits without a key: 240 requests/minute, 1,000/day per IP).
- Fetched by `scripts/openfda.py`; every raw response cached in `data/raw/openfda/` (git-ignored, re-downloadable).
- Licence: openFDA data is public domain (US government work, CC0); see https://open.fda.gov/license/.
- First fetch: 5 Dec 2026.

## NLEM 2022 (India)
- List used: National List of Essential Medicines 2022, Ministry of Health and Family Welfare, Government of India
  (notified 13 Sep 2022). Copy hosted by NHSRC (MoHFW's technical support body):
  https://qps.nhsrcindia.org/sites/default/files/2022-09/nlem2022.pdf (4.7 MB, downloaded 5 Dec 2026)
  -> `data/raw/nlem/nlem2022_list.pdf`.
- Committee report (background, changes vs NLEM 2015), CDSCO:
  https://www.cdsco.gov.in/opencms/resources/UploadCDSCOWeb/2018/UploadPublic_NoticesFiles/reportnlem2022.pdf
  -> `data/raw/nlem/nlem2022_report_cdsco.pdf` (not parsed; the report is not the list itself).
- Parsed by `scripts/nlem.py` from `pdftotext -raw` output into `data/nlem_2022.csv` (384 medicines).
- Terms: an Indian government publication. CDSCO's copyright policy
  (https://cdsco.gov.in/opencms/opencms/en/Copyright-Policy/) asks that material not be reproduced without permission
  and that the source be acknowledged. We use the list only as a set of medicine names (facts) and credit the source;
  we do not redistribute the PDF. Check before publishing `nlem_2022.csv` itself on Hugging Face/Kaggle (open issue).
