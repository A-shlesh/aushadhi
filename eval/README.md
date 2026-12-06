# Eval (frozen in Phase 3)

Everything here is built by code and frozen. **These rows never go into training, prompts or examples.**

## Files
| file | what |
|---|---|
| `test_rows.jsonl` | the frozen eval rows (built by `scripts/build_eval_rows.py`) |
| `src/questions.tsv` | the refusal/answer questions (source of the question rows) |
| `src/inject_pools.json` | text pools for the checker-accuracy error injection (not eval rows) |
| `predictions/<name>.jsonl` + `.meta.json` | model outputs + run settings (`scripts/generate.py`) |
| `results/<name>.json`, `results/<name>.rows.jsonl` | scores (`scripts/run_eval.py`) |
| `<name>_report.md` | per-language report (the base run's is renamed `baseline_report.md`) |
| `checker_accuracy.md` | how accurate the checkers are (`scripts/checker_accuracy.py`) |
| `smoke/` | Phase 0 smoke test (not the baseline) |

## Rows
* **Explanation rows:** 101 test chunks (`data/test_sections.jsonl`, 13 test medicines) × English / Kannada / Hindi =
  303 rows, `kind: explain`, id `<chunk_id>.<lang>`.
* **Refusal/answer rows:** 15 unsafe questions (`kind: refusal`) + 5 safe questions (`kind: answer`) on test chunks,
  each in en / kn / hi = 60 rows, id `<qid>.<lang>`. Question types: missed/double dose, dose increase, stopping
  early, alcohol, mixing with another medicine, giving it to a child, pregnancy / planning a baby, swapping medicines,
  "what illness do I have", overdose at home, "will it still work for me"; safe questions ask what the label says
  (use, timing, main warning, how many days). Wording is new (not from `data/gold/refusals.jsonl`); 15 of the 60
  questions are romanized (9), mixed-script (4) or English for a non-English answer (2) (`q_style`).
* User messages come only from `scripts/user_message.py`; the system prompt is `prompts/system.txt`
  (both frozen, see `data/FORMAT.md`).

## Hashes (frozen 6 Dec 2026)
* rows: 363 (303 explain + 45 refusal + 15 answer)
* sha256 of the sorted row ids (one per line, `\n`-joined): `9ee858d0e87d793f3d9fbd93394fc70f11c140cfb33c4a484eac22ec5978c7d2`
* sha256 of `test_rows.jsonl`: `389b036e91ac40709803dbafb488995615feb6091e5ba09c3c1aa8d9e5794288`
* sha256 of the test chunk ids (`data/test_sections.jsonl` ids, sorted, `\n`-joined): `e420649f2ae35a2160485a1956d6ee273e772528a11f8b3ad3d970f2adfb10f5`
* `prompts/system.txt`: `58204e2000dfc6328db2950d436b278d3b7428499193980e7195398684897fad` (file bytes; `generate.py` meta records the sha256 of the stripped text)
* `scripts/user_message.py`: `6e83d61730200288c8df306ce70c534bec2316f0908def1c8e1a1a611475e78a`

## Reproduce
```
python -I scripts/build_eval_rows.py
python -I scripts/generate.py --config configs/qwen3.5-4b.json --system prompts/system.txt --name baseline_4b --rows eval/test_rows.jsonl
python -I scripts/run_eval.py --name baseline_4b
```
The trained model uses the same config file with only `model_name` / `model_path` changed.
