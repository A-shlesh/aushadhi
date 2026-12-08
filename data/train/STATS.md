# Phase 4 training set: stats and dataset card

Built by `scripts/assemble_train.py` (seeded; every check is an assert). Files:

| File | Rows | What |
|---|---|---|
| `train.jsonl` | 4,011 | id, source, lang, section, kind, medicine, chunk_id, question, prompt (user message), completion |
| `val.jsonl` | 224 | same; 10 whole train medicines held out |
| `train.csv` / `val.csv` | same | `prompt, completion` for AutoScientist; prompt = `prompts/system.txt` + blank line + user message. Git-ignored (22 MB); rebuild with the script |
| `spot_fixes.jsonl` | 10 | drops / text fixes from the final spot-read |

## What the model learns
One section of an official medicine label (US FDA text, Indian generic name) explained in plain English, Kannada
or Hindi. It only restates the label, keeps every serious warning, writes numbers as digits, and ends with the
fixed "ask your doctor or pharmacist" line. Personal-advice questions get the fixed refusal opener plus the
relevant label line; label-only questions get an answer from the label.

## Size and mix (train + val = 4,235)

| | English | Kannada | Hindi | Total |
|---|---|---|---|---|
| explain | 1,217 | 1,223 | 1,147 | 3,587 |
| refusal | 147 | 150 | 148 | 445 |
| answer | 76 | 67 | 60 | 203 |
| **total** | 1,440 | 1,440 | 1,355 | 4,235 |

- Question rows: 648 = 15.3% of the set; refusal : answer = 2.2 : 1.
- Sources: improve-en 1,179, improve-kn 1,185, improve-hi 1,109, question-invent 236, question-expand-hi 175,
  question-expand-kn 165, gold 186 (all gold in train; 6 gold rows dropped by the test-overlap rule).
- Medicines: 191 (172 train medicines + 19 gold seed medicines). Val medicines: amoxicillin, fluconazole,
  folic_acid, gefitinib, haloperidol, miltefosine, nevirapine, sodium_valproate, telmisartan, trihexyphenidyl.
- Sections: warnings 730, dosage 705, uses 570, side_effects 501, contraindications 417, overdose 301,
  children 250, boxed_warning 252, pregnancy 207, OTC sections 303.
- Explain length (words, median / max): en 105 / 168, kn 75 / 167, hi 125 / 228.
- **Test-text overlap rule:** 87 rows were dropped whose label text also appears word for word in a frozen test chunk.
  These were one-line boilerplate shared across labels ("If pregnant or breast-feeding, ask a health professional
  before use.", "Safety and effectiveness in pediatric patients have not been established.") and one partial
  corticosteroid paragraph. `assemble_train.py` asserts 0 such rows.

## How it was made
1. `select_train_chunks.py`: 1,524 clean chunks from 172 train medicines (flagged chunks and framycetin skipped),
   section caps, spread over medicines.
2. Explain rows: Adaption **Improve Data Quality, direct mode** ("I don't have completion"), one rules-only
   Blueprint per language (`blueprints/{en,kn,hi}.txt`), all recipes off. Pilot 100 + batches 500 + 924 per
   language. Prompts built by our code; exports joined back by exact prompt.
3. Question rows: 100 questions from **Invent a Dataset**, classified by hand (54 refusal, 23 answer, 23 dropped),
   translated with **Expand → Localize** (hi, kn; 7 bad translations dropped). Each question paired by code
   with real train chunks of the right section; completions from Improve direct with `q_refusal.txt` /
   `q_answer.txt`.
4. `filter_train.py` on every row (frozen `checkers.py` + stricter rules), then `assemble_train.py`.

## Filter drop rates

| Rows | In | Kept | Rate |
|---|---|---|---|
| explain (pilot + batches) | 4,572 | 3,563 | 77.9% (en 79%, kn 80%, hi 75%) |
| question (qpilot2 + qscale) | 903 | 766 | 84.8% (refusal 92%, answer 69%) |

Explain rows failing per group (a row can fail several): facts 9.4%, Latin words in kn/hi 5.1%, strict sentence
length 4.7%, form (too long, repetition) 3.3%, personal advice 1.6%, serious warning missing 1.4%, script 0.7%,
copying from gold 0.3%. Top reasons: Latin word 228, long sentence 213, dropped number 193, invented number 180.
Question rows: answer rows that refused anyway 69, long sentence 28, Latin word 20.

Copy check: 12-word runs shared with any gold completion → drop (13 explain + 4 question rows).

## Assembly steps (counts)
- 11 rows dropped: broken character (U+FFFD) in Adaption output.
- 21 rows dropped: garbled label chunks (salicylic_acid uses / stop_use / when_using) and explain rows of
  "see another section" chunks (griseofulvin, azathioprine pregnancy; rifampicin children; ethinylestradiol +
  levonorgestrel pregnancy), where the model invented content.
- Spot-read: 2 more rows dropped, 6 text fixes; 12 Kannada openers "X ... ನೀವು ತೆಗೆದುಕೊಳ್ಳಬಾರದು." changed to
  "ಕೆಲವರು" (some people), since the label gives conditions.
- 165 Adaption refusal rows sampled out (seeded, 133 per language) to keep questions near 15%.
- Duplicate prompts: 0.

## Leakage and format checks (all 0)
Test medicines; seed medicines outside gold rows; non-gold medicines outside the train split; chunks outside
the selection; flagged chunks; framycetin; eval chunk ids, eval prompts and eval questions
(`eval/test_rows.jsonl`, `eval/src/questions.tsv`); gold chunks reused by Adaption rows; duplicate prompts;
val medicines in train; empty text or U+FFFD; Language-line mismatch; rows failing the filter on re-check.
CSV files are read back and compared byte-for-byte (UTF-8). Gold: `check_gold.py` 120/120 + 72/72 pass.

## Credits (Adaption)

| Tool | Runs | Credits |
|---|---|---|
| Improve direct, explain (pilot + 2 batches × 3 languages) | 9 | ~48 |
| Improve direct, questions (pilots + scale) | 7 | ~16 |
| Improve with text (Forge, 2 tries; not used) | 2 | 2 |
| Invent a Dataset (100 questions) | 1 | 10 |
| Expand → Localize (hi, kn questions) | 2 | 2 |
| Visualize | 3 questions | 0 |
| **Total** | | **78** (1,227 → 1,149) |

## Known limits
- Label text is US FDA wording; Indian brand facts are not covered.
- Hindi explanations run longer than English (median 124 vs 105 words) within the length caps.
- The spot-read was done by three reviewer models (20 rows per language), not a native speaker: 4 wrong of 60
  (all fixed or dropped), most others minor (added glosses, bookish words, small omissions).
- Some refusal rows pair a question with a label for a different kind of medicine (e.g. a blood-pressure
  question with a donepezil label); the reply still refuses correctly.
