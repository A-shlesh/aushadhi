# Aushadhi (ಔಷಧಿ / औषधि)

A small open model that explains official medicine labels in plain **English, Kannada and Hindi**, and runs **offline on an Android phone**.

> The label is the truth; we just make it readable, in your language, without internet.

**Safety:** the model only restates the label. It gives no personal medical advice and never changes a dose. Every answer ends with "ask your doctor or pharmacist". This project is **not medical advice**.

Status: work in progress, built for the Adaptive Intelligence Challenge by Adaption (Dec 2026).

## How it works
1. **Medicines:** India's National List of Essential Medicines (NLEM 2022), 384 medicines.
2. **Labels:** official US FDA labels from [openFDA](https://open.fda.gov/) (public domain), matched by generic name (paracetamol → acetaminophen, salbutamol → albuterol, ...).
3. **Sections:** each label is cleaned and split into short sections (uses, dosage, warnings, side effects, ...). Doses, numbers and serious warnings are extracted by code, so outputs can be fact-checked.
4. **Model:** Qwen3.5 4B, fine-tuned to explain a section in the chosen language, then quantized to 4-bit GGUF for the phone.
5. **Evaluation:** a frozen test set of medicines never seen in training, scored by rule-based checkers (facts kept, nothing invented, warnings covered, right script, no advice), before vs after training.

## Data so far
| | count |
|---|---|
| NLEM medicines | 384 |
| with a usable openFDA label | 205 |
| label sections (chunks) | 4,746 |
| test / seed / train medicines | 13 / 20 / 172 |

Details: [`data/STATS.md`](data/STATS.md) · formats: [`data/FORMAT.md`](data/FORMAT.md) · sources and terms: [`data/raw/SOURCE.md`](data/raw/SOURCE.md)

## Repo layout
```
scripts/   data pipeline (nlem, name_map, openfda, label_text, facts, build_sections, make_splits, stats) + llama.cpp runner (generate.py)
configs/   model + sampling settings for local runs
data/      medicine list, name map, cleaned sections, splits (raw downloads are not committed)
eval/      smoke test outputs; baseline and final eval to come
tests/     unit tests
```

## Run
Python 3.12+, standard library only. `pdftotext` (poppler) is needed to parse the NLEM PDF.
```
python -m unittest discover -s tests
python scripts/build_sections.py
python scripts/make_splits.py --check
```
Local inference needs a llama.cpp build in `tools/` and a GGUF model in `models/` (see `configs/`).

## Notes
- Labels are US FDA labels: brands and doses can differ in India.
- Sources: openFDA (CC0); NLEM 2022, Ministry of Health and Family Welfare, Government of India.
