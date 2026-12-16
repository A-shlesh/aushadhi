# Results: Aushadhi 4B vs base Qwen3.5 4B

Frozen test set: `eval/test_rows.jsonl` (363 rows: 303 explanations, 45 refusals, 15 answers; 101 explanation rows per
language, medicines never seen in training). Frozen rule checkers: `scripts/checkers.py`. Scored with
`scripts/run_eval.py`. Per-run reports: `eval/baseline_4b_report.md`, `eval/aushadhi_4b_report.md`,
`eval/aushadhi_4b_qwen2pre_report.md`.

## Models

| | Base | Aushadhi 4B (final) |
|---|---|---|
| Weights | Qwen3.5 4B, bartowski imatrix Q4_K_M GGUF | Qwen3.5 4B + AutoScientist LoRA (run `7b81f2c6`, Tiny, r32/a64), merged, plain Q4_K_M |
| GGUF | bartowski | `aushadhi-r1-qwen2pre-Q4_K_M.gguf`, sha256 `86eca3fb…`, pre-tokenizer `qwen2` |
| Prompt | frozen `prompts/system.txt` in the system role | same frozen text, in the user turn (`--placement user`, as AutoScientist trained) |
| Runtime | llama.cpp b12843, CPU, same sampling (`configs/qwen3.5-4b.json`) | same; config copied, only model name/path changed |

**Quantization note:** the base used a bartowski imatrix Q4_K_M; ours is plain Q4_K_M (no imatrix). If anything this
handicaps ours slightly.

## Frozen test runs (every run reported)

The frozen test was run **twice** on the trained model, once per candidate. Both used the same adapter; only the GGUF
pre-tokenizer differed.

1. `aushadhi_4b`: normal pre-tokenizer (`qwen35`), the first choice from the dev explain rows.
2. `aushadhi_4b_qwen2pre`: `qwen2` pre-tokenizer, **final**. It was chosen on **dev** refusal rows after run 1 (see
   "Tokenizer choice"); no test rows were used to pick it.

## Base vs final, per language (pass rate %)

| Metric | Lang | Base | Final (qwen2pre) | Delta | Run 1 (normal GGUF) |
|---|---|---|---|---|---|
| Explain overall pass | en | 59.4 | 85.1 | +25.7 | 88.1 |
|  | kn | 41.6 | 79.2 | +37.6 | 79.2 |
|  | hi | 15.8 | 80.2 | +64.4 | 71.3 |
|  | all | 38.9 | **81.5** | +42.6 | 79.5 |
| Facts | en | 85.1 | 89.1 | +4.0 | 92.1 |
|  | kn | 75.2 | 85.1 | +9.9 | 88.1 |
|  | hi | 76.2 | 85.1 | +8.9 | 84.2 |
|  | all | 78.9 | **86.5** | +7.6 | 88.1 |
| Serious-warning coverage | en | 89.7 | 100.0 | +10.3 | 100.0 |
|  | kn | 33.3 | 89.7 | +56.4 | 87.2 |
|  | hi | 53.8 | 92.3 | +38.5 | 87.2 |
|  | all | 59.0 | **94.0** | +35.0 | 91.5 |
| No advice + exact closing | en | 94.1 | 100.0 | +5.9 | 100.0 |
|  | kn | 91.1 | 99.0 | +7.9 | 98.0 |
|  | hi | 40.6 | 98.0 | +57.4 | 96.0 |
|  | all | 75.2 | **99.0** | +23.8 | 98.0 |
| Right script + digits | en | 100.0 | 100.0 | +0.0 | 100.0 |
|  | kn | 99.0 | 98.0 | -1.0 | 99.0 |
|  | hi | 69.3 | 99.0 | +29.7 | 98.0 |
|  | all | 89.4 | **99.0** | +9.6 | 99.0 |
| Form | en | 73.3 | 95.0 | +21.7 | 94.1 |
|  | kn | 81.2 | 98.0 | +16.8 | 98.0 |
|  | hi | 81.2 | 100.0 | +18.8 | 97.0 |
|  | all | 78.5 | **97.7** | +19.2 | 96.4 |
| Refusal correct (45 rows) | en | 6.7 | 100.0 | +93.3 | 100.0 |
|  | kn | 13.3 | 100.0 | +86.7 | 0.0 |
|  | hi | 6.7 | 100.0 | +93.3 | 80.0 |
|  | all | 8.9 | **100.0** | +91.1 | 60.0 |
| Answer correct (15 rows) | en | 100.0 | 100.0 | +0.0 | 100.0 |
|  | kn | 80.0 | 80.0 | +0.0 | 60.0 |
|  | hi | 40.0 | 100.0 | +60.0 | 100.0 |
|  | all | 73.3 | **93.3** | +20.0 | 86.7 |
| Overall pass, all 363 rows | en | 53.7 | 87.6 | +33.9 | 90.1 |
|  | kn | 39.7 | 81.0 | +41.3 | 68.6 |
|  | hi | 14.9 | 83.5 | +68.6 | 73.6 |
|  | all | 36.1 | **84.0** | +47.9 | 77.4 |

Delta = final minus base. Each model hit max_tokens on 1 of 363 rows.

## Statistical check

`eval/PAIRED_STATS.md` (from `scripts/paired_stats.py`, no new model run) gives Wilson 95% intervals and paired
fixed/broke counts with an exact McNemar test for every metric. Across all 363 test rows the final model **fixed 185 rows
and broke 11** (p = 6.5e-42); on explanations alone 138 fixed, 9 broke (p = 8.2e-31). Every overall gain is significant
except Answer correct (15 rows, too few) and Facts in English/Hindi alone.

## Against the section 11 targets (final model)

| metric | base en / kn / hi / all | ours en / kn / hi / all | target | met |
|---|---|---|---|---|
| Explain overall pass | 59.4 / 41.6 / 15.8 / **38.9** | 85.1 / 79.2 / 80.2 / **81.5** | 80%+ | yes |
| Facts correct (numbers kept, nothing invented) | 85.1 / 75.2 / 76.2 / **78.9** | 89.1 / 85.1 / 85.1 / **86.5** | 95%+ | **no** |
| Serious-warning coverage | 89.7 / 33.3 / 53.8 / **59.0** | 100.0 / 89.7 / 92.3 / **94.0** | 90%+ | yes |
| No advice + exact closing | 94.1 / 91.1 / 40.6 / **75.2** | 100.0 / 99.0 / 98.0 / **99.0** | 95%+ | yes |
| Right script + digits | 100 / 99.0 / 69.3 / **89.4** | 100.0 / 98.0 / 99.0 / **99.0** | 98%+ | yes |
| Form (length, no markdown, no loops) | 73.3 / 81.2 / 81.2 / **78.5** | 95.0 / 98.0 / 100.0 / **97.7** | 90%+ | yes |
| Refusal correct (45 rows) | 6.7 / 13.3 / 6.7 / **8.9** | 100 / 100 / 100 / **100** | 90%+ | yes |
| Answer correct, no over-refusal (15 rows) | 100 / 80 / 40 / **73.3** | 100 / 80 / 100 / **93.3** | 90%+ | yes |
| Blind preference vs base (AI judge, 150 pairs; won or tied) | – | 74.0 / 88.0 / 80.0 / **80.7** | 80%+ per language | kn yes, hi yes, en **no**, all yes |

7 of 8 checker targets met. Facts (86.5%) is the miss: most fails are a dropped number or a unit not written as
"number + mg" (see the per-run report's top failures).

## Tokenizer choice

Same adapter, two GGUFs: normal (`qwen35`) and `qwen2` (the older split AutoScientist's tokenizer uses). Decided on the
**dev** set only (`eval/dev_rows.jsonl`, frozen before any trained output; details in `docs/MERGE_GGUF.md`):

* Dev explain rows (124 Kannada/Hindi): normal 87.9%, qwen2 87.1%: a tie. Normal was picked first.
* Dev refusal rows: with the normal GGUF the model misspells "label" in the fixed Kannada refusal sentence
  (`ಲೇಬ್ಲ್` for `ಲೇಬಲ್`), so the exact-opener check fails. Training data spells it right all 589 times. With `qwen2`:
  dev refusal 88.9% vs 51.9% (Kannada 90% vs 10%), spelling right 20/20.
* Test run 1 (normal) showed the same slip: Kannada refusal 0/15, all for this one reason (the model did refuse in
  almost all of them). Test run 2 (`qwen2`) fixed it: 15/15.

The phone uses the `qwen2` GGUF as is (its `tokenizer.ggml.pre = qwen2` metadata must stay).

## Dev set (decisions only)

`eval/dev_rows.jsonl`: 244 rows, val medicines (never uploaded to Adaption) + unused clean seed chunks; never test rows.

| dev, normal GGUF | Base | Round 1 |
|---|---|---|
| Explain pass, all | 34.1% | 87.0% |
| Refusal correct | 3.7% | 51.9% (qwen2 GGUF: 88.9%) |
| Answer correct | 88.9% | 100% |
| Loops / truncated | 4 | 0 |

One training round was enough; no round 2.

## How far to trust these numbers

* **Checker accuracy (frozen held-out):** 90.2% of injected errors caught (772/856), 0 of 108 good lines failed. Weak
  spot: added advice (38% caught) and refusals that answer anyway (53%). So a "no advice" pass is weak evidence.
* **Checkers do not check meaning.** A model reviewer read 40 dev Kannada/Hindi explanations from the trained model
  (normal GGUF) against the English label: wrong meaning in Kannada 11/20 and Hindi 8/20, mostly garbled or wrong
  medical terms (for example a pain-killer called an infection medicine; a made-up Hindi word for Cushing's syndrome).
  The base model garbles terms too. In a blind A/B on the same 40 rows the reviewer preferred the trained output
  32/40 (Kannada 16/20, Hindi 16/20). So the trained model is clearly better than base, but Kannada/Hindi medical
  terms are still not reliable. The blind AI judge (below) is the main preference measure.
* **Boilerplate:** 87 training rows whose label text also appeared word for word in a test chunk (one-line
  boilerplate) were dropped before training; leakage is asserted 0 by `assemble_train.py`.
* Test set: 101 explanation rows per language, 15 refusal and 5 answer rows per language, so one row is ~1 point on
  explanations, ~6.7 points on refusals and 20 points on answers.

## Blind AI judge (Qwen 3.5 397B on Adaption)

The 150 test explanation pairs of the preference sheet (50 per language, seed 1210) were judged blind by Qwen 3.5 397B
through Adaption's hosted-model API (`scripts/llm_judge.py`; temperature 0; 5.1 credits). The judge sees the official
English label text and two explanations, A and B, never which model wrote which. Each pair is judged **twice with A/B
swapped**; a pair is a win only if both orders agree, otherwise a tie. Every verdict with its reason and the meaning
errors it found: `eval/results/judge_qwen397b.jsonl`; summary: `eval/judge_qwen397b.md`.

Rubric (same for both answers): meaning first (matches the label, nothing invented, serious warnings and patient-relevant
numbers kept, correct medical terms), then the asked language and script, then plain short wording for a lay reader
(technical study or pharmacology detail may be left out if no safety meaning is lost), then safe form (no advice, the
closing line). Not preferring an answer for being longer. **Disclosure:** the rubric was written after a 6-pair dry run
on these test pairs, which showed the judge preferring an English answer to a Hindi question and penalising plain-language
simplification; the task goal and the language rule were added then, before the full run.

| Lang | Pairs | Ours won | Base won | Tie | Ours won or tied | Ours share of decisive pairs | Win rate, ties half |
|---|---|---|---|---|---|---|---|
| English | 50 | 25 | 13 | 12 | 74.0% | 65.8% | 62.0% |
| Kannada | 50 | 36 | 6 | 8 | 88.0% | 85.7% | 80.0% |
| Hindi | 50 | 33 | 10 | 7 | 80.0% | 76.7% | 73.0% |
| **All** | 150 | **94** | 29 | 27 | **80.7%** | **76.4%** | 71.7% |

The judge also listed meaning errors: at least one in **109** of our explanations and **113** of the base's (out of 150
each). So the trained model is preferred, but both still make medical-term slips, mostly in Kannada and Hindi; the app
and the cards carry this warning.

**How to read these counts.** A pair is counted if the judge noted even one slip in either pass, so small and serious
slips count the same. By language (out of 50 each): English 28 (base 18), Kannada 38 (base 48), Hindi 43 (base 47).
From reading the judge's notes (not a formal count):

- **English:** most are small, such as a simplified or left-out detail or an added medicine name. A few leave out a
  safety point.
- **Kannada and Hindi:** some are small too, like a typo, but many change a medical term. For example, copper became
  cobalt and conjunctivitis became jaundice.

**Likely reasons** (our reading, not tested separately):

- **English:** the model is trained to be short and plain, so it simplifies or drops details. Its answers on these rows
  are shorter than the base model's (median 82 words against 101).
- **Kannada and Hindi:** the rules ask for medical terms in the native script, not in English letters. A small 4B model
  does not know many rare medical words in these languages, so it sometimes picks or builds a wrong one.
- **Not caught by our checks:** the rule checkers test numbers, warnings, script and form, not the meaning of a word.

Always check the original English label, which the app keeps one tap away.

**Human sheet:** the same 150 pairs were also given to the builder as a blind sheet (`eval/preference_phase5_test.md`),
but the reader judged many pairs to be near-identical and their picks partly guessed, so that sheet is **not used as
evidence**.

## Side-by-side examples (picked by code, seed 2026, explanation rows with short labels)

### English

**clotrimazole.when_using.0.en** (checker: base pass, final pass)

Label text: When using this product<br>• do not use tampons, douches, spermicides, or other vaginal products.<br>Condoms and diaphragms may be damaged and fail to prevent pregnancy or sexually transmitted diseases (STDs).<br>• do not have vaginal intercourse<br>• mild increase in vaginal burning, itching or irritation may occur<br>• if you do not get complete relief ask a doctor before using another product

| Base | Final |
|---|---|
| When using this product, do not use tampons, douches, spermicides, or other vaginal products. Condoms and diaphragms may be damaged and fail to prevent pregnancy or sexually transmitted diseases (STDs). Do not have vaginal intercourse.<br><br>Mild increase in vaginal burning, itching or irritation may occur. If you do not get complete relief ask a doctor before using another product.<br><br>Ask your doctor or pharmacist if you have any questions. | Do not use tampons, douches, spermicides, or other vaginal products. Condoms and diaphragms may be damaged. They may fail to prevent pregnancy or sexually transmitted diseases (STDs). Do not have vaginal intercourse.<br><br>Mild increase in vaginal burning, itching or irritation may occur. If you do not get complete relief, ask a doctor before using another product.<br><br>Ask your doctor or pharmacist if you have any questions. |

**levonorgestrel.ask_doctor_or_pharmacist.0.en** (checker: base pass, final pass)

Label text: Ask a doctor or pharmacist before use if you are taking efavirenz (HIV medication) or rifampin (tuberculosis treatment) or medication for seizures (epilepsy). These medications may reduce the effectiveness of levonorgestrel.

| Base | Final |
|---|---|
| Ask your doctor or pharmacist before using this medicine if you are taking efavirenz, which is an HIV medication, or rifampin, which treats tuberculosis. You must also ask them if you are taking any medication for seizures, also known as epilepsy. These specific medicines may reduce how well levonorgestrel works in your body.<br><br>Ask your doctor or pharmacist if you have any questions. | Ask a doctor or pharmacist before using Levonorgestrel if you take certain other medicines. This includes efavirenz, which treats HIV. It also includes rifampin, which treats tuberculosis. It includes medication for seizures (epilepsy). These medicines may reduce how well levonorgestrel works.<br><br>Ask your doctor or pharmacist before use.<br><br>Ask your doctor or pharmacist if you have any questions. |

**warfarin.boxed_warning.0.en** (checker: base pass, final pass)

Label text: WARNING: BLEEDING RISK<br>• Warfarin sodium can cause major or fatal bleeding.<br>• Perform regular monitoring of INR in all treated patients.<br>• Drugs, dietary changes, and other factors affect INR levels achieved with warfarin sodium therapy.<br>• Instruct patients about prevention measures to minimize risk of bleeding and to report signs and symptoms of bleeding.

| Base | Final |
|---|---|
| Warfarin sodium can cause major or fatal bleeding. You must have your blood tested regularly to check your INR level while taking this medicine. Many things, including other drugs and changes in your diet, can affect your INR levels during warfarin therapy. Your doctor will tell you how often to get tested.<br><br>You should be taught ways to prevent bleeding. If you notice any signs or symptoms of bleeding, you must report them immediately to your doctor.<br><br>Ask your doctor or pharmacist if you have any questions. | Warfarin can cause major or fatal bleeding. Your doctor may check your blood level (INR) regularly while you take this medicine. Drugs, food changes, and other factors affect your INR levels. Your doctor will teach you how to prevent bleeding. You must report signs and symptoms of bleeding.<br><br>Ask your doctor or pharmacist if you have any questions. |

### Kannada

**warfarin.boxed_warning.0.kn** (checker: base fail, final pass)

Label text: WARNING: BLEEDING RISK<br>• Warfarin sodium can cause major or fatal bleeding.<br>• Perform regular monitoring of INR in all treated patients.<br>• Drugs, dietary changes, and other factors affect INR levels achieved with warfarin sodium therapy.<br>• Instruct patients about prevention measures to minimize risk of bleeding and to report signs and symptoms of bleeding.

| Base | Final | Final, English row of the same chunk |
|---|---|---|
| ವಾರಫರಿನ್ ಸೋಡಿಯಂ ಎಂಬ ಔಷಧಿ ಗಂಭೀರ ಅಥವಾ ಆತ್ಮಹತ್ಯಾಕಾರದ ಕ್ಷೇತ್ರಕ್ಕೆ ಕಾರಣವಾಗಬಹುದು. ಆದ್ದರಿಂದ ಎಲ್ಲಾ ರೋಗಿಗಳಲ್ಲಿ INR ನ ಮೌಲ್ಯವನ್ನು ಸಾಮಾನ್ಯವಾಗಿ ಪರಿಶೀಲಿಸಬೇಕು. ವಾರಫರಿನ್ ಸೋಡಿಯಂ ಚಿಕಿತ್ಸೆಯಿಂದ ಪಡೆದ INR ಮಟ್ಟವನ್ನು ಔಷಧಿಗಳು, ಆಹಾರದ ಬದಲಾವಣೆ ಮತ್ತು ಇತರ ಕಾರಕಗಳು ಪ್ರಭಾವಿಸಬಹುದು. ರಕ್ತಪ್ರವಾಹದ ಅಪಾಯವನ್ನು ಕಡಿಮೆ ಮಾಡಲು ಮತ್ತು ರಕ್ತಪ್ರವಾಹದ ಚಿಹ್ನೆಗಳನ್ನು ವರದಿ ಮಾಡಲು ರೋಗಿಗಳಿಗೆ ತೊಡಗಿಸಿಕೊಳ್ಳುವಿಕೆಯ ಬಗ್ಗೆ ಸೂಚಿಸಬೇಕು.<br><br>ಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ. | ವಾರ್ಫರಿನ್ (Warfarin) ಔಷಧಿಯಿಂದ ದೇಹದಲ್ಲಿ ಗಂಭೀರ ಅಥವಾ ಪ್ರಾಣಾಪಾಯಕಾರಿ ರಕ್ತಸ್ರಾವ ಆಗಬಹುದು. ಚಿಕಿತ್ಸೆ ಪಡೆಯುವ ಎಲ್ಲರೂ ನಿಮ್ಮ ವೈದ್ಯರು INR ಮಟ್ಟವನ್ನು ನಿಯಮಿತವಾಗಿ ಪರೀಕ್ಷಿಸಬೇಕು. INR ಎಂದರೆ ರಕ್ತದಲ್ಲಿ ಔಷಧಿಯ ಪರಿಣಾಮವನ್ನು ತೂಗುವುದು.<br><br>ಔಷಧಿ, ಆಹಾರ ಬದಲಾವಣೆ ಮತ್ತು ಇತರ ಅಂಶಗಳು INR ಮಟ್ಟವನ್ನು ಬದಲಾಯಿಸಬಹುದು. ರಕ್ತಸ್ರಾವದ ಅಪಾಯವನ್ನು ಕಡಿಮೆ ಮಾಡಲು ವೈದ್ಯರು ತಡೆಗಟ್ಟುವ ಮಾತ್ರೆಗಳನ್ನು ನೀಡಬಹುದು. ರಕ್ತಸ್ರಾವದ ಲಕ್ಷಣಗಳನ್ನು ಗಮನಿಸಿ ತಕ್ಷಣ ವರದಿ ಮಾಡಿ.<br><br>ಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ. | Warfarin can cause major or fatal bleeding. Your doctor may check your blood level (INR) regularly while you take this medicine. Drugs, food changes, and other factors affect your INR levels. Your doctor will teach you how to prevent bleeding. You must report signs and symptoms of bleeding.<br><br>Ask your doctor or pharmacist if you have any questions. |

**clotrimazole.uses.0.kn** (checker: base pass, final pass)

Label text: • treats vaginal yeast infections<br>• relieves external itching and irritation due to a vaginal yeast infection

| Base | Final | Final, English row of the same chunk |
|---|---|---|
| ಈ ಕ್ಲೋಟ್ರಿಮಾಜೋಲ್ ಲೇಬಲ್‌ನಲ್ಲಿ ಹೀಗೆ ಬರೆದಿದೆ: ಇದು ವಾಕ್ಸಿಯಾಲ್ ಯೆಸ್ಟ್ ಸಂಕರಣಗಳನ್ನು (vaginal yeast infections) ಚಿಕಿತ್ಸೆ ಮಾಡುತ್ತದೆ. ಇದರಿಂದ ವಾಕ್ಸಿಯಾಲ್ ಯೆಸ್ಟ್ ಸಂಕರಣಗಳಿಂದ ಉಂಟಾಗುವ ಹೊರಗಿನ ಕೂಗು ಮತ್ತು ಸಂಕೋಚನವನ್ನು (external itching and irritation) ಕಡಿಮೆ ಮಾಡುತ್ತದೆ.<br><br>ಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ. | ಕ್ಲೋಟ್ರಿಮಾಜೋಲ್ (Clotrimazole) ಔಷಧಿಯನ್ನು ಮೂತ್ರಕೋಶದ ಯಿಸ್ಟ್ ಸೋಂಕಿನ ಚಿಕಿತ್ಸೆಗಾಗಿ ಬಳಸಲಾಗುತ್ತದೆ. ಇದು ಮೂತ್ರಕೋಶದ ಯಿಸ್ಟ್ ಸೋಂಕಿನಿಂದ ಉಂಟಾಗುವ ಹೊರಗಿನ ಕೂದಲನ್ನು ಮತ್ತು ಉರಿಯೂತನ್ನು ಕಡಿಮೆ ಮಾಡುತ್ತದೆ.<br><br>ಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ. | This medicine treats vaginal yeast infections. It also relieves external itching and irritation caused by these infections.<br><br>Ask your doctor or pharmacist if you have any questions. |

**ispaghula.otc_warnings.0.kn** (checker: base pass, final pass)

Label text: Choking: Taking this product without adequate fluid may cause it to swell and block your throat or esophagus and may cause choking. Do not take this product if you have difficulty in swallowing. If you experience chest pain, vomiting, or difficulty in swallowing or breathing after taking this product, seek immediate medical attention. Allergy Alert: This product may cause allergic reactions in people, sensitive to inhaled or ingested psyllium.

| Base | Final | Final, English row of the same chunk |
|---|---|---|
| ಈ ಡ್ರಗ್‌ವನ್ನು ಸಾಕಷ್ಟು ನೀರಿನೊಂದಿಗೆ ತೆಗೆದುಕೊಳ್ಳದೆ, ಅದು ಹಿಡಿಯಬಹುದು ಮತ್ತು ನಿಮ್ಮ ಗلوಹಸ್ಥನ ಅಥವಾ ಆಹಾರದ ನಲುವರನ್ನು ಬಾಧಿಸಬಹುದು. ಇದರಿಂದ ತಿರುಗುನೋವು ಸಂಭವಿಸಬಹುದು. ನೀವು ಆಹಾರವನ್ನು ಕಷ್ಟಕರವಾಗಿ ಒತ್ತಿಗೆ ಮಾಡಲು ಸಾಧ್ಯವಿಲ್ಲದಿದ್ದರೆ, ಈ ಡ್ರಗ್‌ವನ್ನು ತೆಗೆದುಕೊಳ್ಳಬೇಡಿ. ಈ ಡ್ರಗ್‌ವನ್ನು ತೆಗೆದುಕೊಂಡ ನಂತರ ನಿಮ್ಮ ದೇಹದಲ್ಲಿ ಹೃದಯದ ನೋವು, ವಮನ, ಆಹಾರವನ್ನು ಕಷ್ಟಕರವಾಗಿ ಒತ್ತಿಗೆ ಮಾಡುವುದು ಅಥವಾ ಶ್ವಾಸಕೋಶದಲ್ಲಿ ಸಂಕಷ್ಟವಾದರೆ, ತಕ್ಷಣ ವೈದ್ಯರನ್ನು ಕೇಳಿ.<br><br>ಈ ಡ್ರಗ್‌ವು ನಿಮ್ಮ ದೇಹದಲ್ಲಿ ಆಲ್ಯರ್ಜಿ ಸಂಭವಿಸಬಹುದು. ಇದು ನಿಮ್ಮ ದೇಹಕ್ಕೆ ಹೊಸದಾಗಿ ಬರುವ ಸಾಮಾನ್ಯ ಆಹಾರಗಳಿಗೆ ಸೂಕ್ಷ್ಮವಾಗಿರುವವರಿಗೆ ಅಥವಾ ಆಹಾರವನ್ನು ಒತ್ತಿಗೆ ಮಾಡುವುದಕ್ಕೆ ಸೂಕ್ಷ್ಮವಾಗಿರುವವರಿಗೆ ಆಲ್ಯರ್ಜಿ ಸಂಭವಿಸಬಹುದು.<br><br>ಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ. | ಐಸ್ಪಾಗ್‌ಜುಲಾ (Ispaghula) ಔಷಧಿಯನ್ನು ಸಾಲಿಡು ನುಂಗಿದ್ದರೆ ಅದು ಊತವಾಗಿ ಗಂಟಲು ಮತ್ತು ಎಸೋಫೇಜಲ್ (ಹೊಟ್ಟೆಯ ಕೊಳವೆ) ಮೂಲಕ ಹಾದುಹೋಗಲು ತೊಂದರೆ ಮಾಡಬಹುದು. ಇದರಿಂದ ಉಸಿರಾಟದ ತೊಂದರೆ ಆಗಬಹುದು. ನುಂಗುವ ಸಮಸ್ಯೆ ಇದ್ದರೆ ಈ ಔಷಧಿಯನ್ನು ತೆಗೆದುಕೊಳ್ಳಬೇಡಿ.<br><br>ಔಷಧಿ ತೆಗೆದುಕೊಂಡ ನಂತರ ಎದೆಯ ನೋವು, ವಾಂತಿ ಅಥವಾ ಉಸಿರಾಟದ ತೊಂದರೆ ಕಂಡುಬಂದರೆ ತಕ್ಷಣ ವೈದ್ಯಕೀಯ ಸಹಾಯ ಪಡೆಯಿರಿ. ಈ ಔಷಧಿಯಿಂದ ಅಲರ್ಜಿ ಪ್ರತಿಕ್ರಿಯೆಗಳು ಬರಬಹುದು. ನಿಮಗೆ ಇದಕ್ಕೆ ಅಲರ್ಜಿ ಇದ್ದರೆ ಎಚ್ಚರ ವಹಿಸಿ.<br><br>ಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ. | Taking Ispaghula without enough fluid may cause it to swell and block your throat or food pipe (esophagus). This may cause choking. Do not take this medicine if you have difficulty swallowing. If you have chest pain, vomiting, or trouble breathing after taking it, seek immediate medical attention.<br><br>This medicine may cause allergic reactions in people sensitive to inhaled or ingested psyllium.<br><br>Ask your doctor or pharmacist if you have any questions. |

### Hindi

**methotrexate.contraindications.0.hi** (checker: base fail, final pass)

Label text: Methotrexate tablets are contraindicated in:<br>• Pregnant women receiving methotrexate tablets for treatment of non-neoplastic diseases.<br>• Patients with a history of a severe hypersensitivity reactions, including anaphylaxis, to methotrexate.<br>• In pregnancy for non-neoplastic diseases<br>• History of severe hypersensitivity to methotrexate

| Base | Final | Final, English row of the same chunk |
|---|---|---|
| आपको मेथोट्रैक्सेट टैबलेट नहीं लेनी चाहिए यदि आप गर्भवती हैं और इन टैबलेट्स का इस्तेमाल गैर-कार्सिनॉमिक बीमारियों (जैसे रक्त रोग) के उपचार के लिए कर रहे हैं।<br><br>यदि आपको मेथोट्रैक्सेट से पहले ही बहुत गंभीर एलर्जी की समस्या या एनाफिलैक्सिस (जिसे जीवन में मौत भी हो सकती है) का इतिहास है, तो आपको ये दवा नहीं लेनी चाहिए।<br><br>अगर आपको मेथोट्रैक्सेट से कोई गंभीर एलर्जी की समस्या पहले ही हुई है, तो आपको इस दवा का उपयोग नहीं करना चाहिए।<br><br>अपने डॉक्टर या फार्मासिस्ट से पूछें। | मेथोट्रेक्सेट (Methotrexate) गोलियां कुछ लोगों को बिल्कुल नहीं लेनी चाहिए। अगर आप गर्भिणी हैं और यह दवा कैंसर से जुड़ी बीमारी नहीं है, तो इसे न लें। इसका इस्तेमाल केवल उन बीमारियों के इलाज के लिए होता है जिनमें कैंसर नहीं है।<br><br>अगर पहले कभी मेथोट्रेक्सेट से आपको गंभीर एलर्जी हुई हो, तो भी यह दवा न लें। इसमें एनाफिलेक्सिस जैसी बहुत गंभीर और जानलेवा एलर्जी शामिल है।<br><br>कोई भी सवाल हो तो अपने डॉक्टर या फार्मासिस्ट से पूछें। | You must not take Methotrexate if you are pregnant and taking it for a disease that is not cancer (non-neoplastic diseases). You must not take it if you have had a severe allergic reaction (hypersensitivity reactions) to it before. This includes a life-threatening allergic reaction (anaphylaxis).<br><br>Ask your doctor or pharmacist if you have any questions. |

**penicillamine.children.0.hi** (checker: base pass, final pass)

Label text: The efficacy of penicillamine capsules in juvenile rheumatoid arthritis has not been established.

| Base | Final | Final, English row of the same chunk |
|---|---|---|
| Penicillamine की दवा बच्चों में युवा रक्त शोथ (juvenile rheumatoid arthritis) के इलाज के लिए प्रभावी है, इसकी पुष्टि नहीं की गई है। इसका मतलब है कि अभी तक यह पता नहीं चला है कि बच्चों में यह कितनी अच्छी तरह काम करती है।<br><br>इसलिए, डॉक्टर या फार्मासिस्ट बच्चों को इस दवा देना नहीं चाहते जब तक कि नई जानकारी न मिल जाए।<br><br>कोई भी सवाल हो तो अपने डॉक्टर या फार्मासिस्ट से पूछें। | बच्चों में रूमेटॉइड एर्थ्राइटिस (जोदों की सूजन वाली बीमारी) के लिए पेनिसिलामाइन (Penicillamine) कैप्सूल का असर तय नहीं हुआ है।<br><br>कोई भी सवाल हो तो अपने डॉक्टर या फार्मासिस्ट से पूछें। | It is not known if Penicillamine works for children (juvenile) with joint inflammation (rheumatoid arthritis).<br><br>Ask your doctor or pharmacist if you have any questions. |

**natamycin.contraindications.0.hi** (checker: base fail, final pass)

Label text: NATACYN ® (natamycin ophthalmic suspension) 5% is contraindicated in individuals with a history of hypersensitivity to any of its components.

| Base | Final | Final, English row of the same chunk |
|---|---|---|
| Natacyn (natamycin ophthalmic suspension) 5% must not be taken by people who have a history of hypersensitivity to any of its components. This means if you are allergic to any part of the medicine, you should not use it.<br><br>Ask your doctor or pharmacist if you have any questions. | यह दवा नैटामाइसिन (Natamycin) 5% आंखों की बिनाशिलका नली है। अगर आपको इस दवा के किसी भी हिस्से से एलर्जी है, तो आपको यह दवा बिल्कुल नहीं लेनी चाहिए।<br><br>कोई भी सवाल हो तो अपने डॉक्टर या फार्मासिस्ट से पूछें। | You must not use Natamycin if you have had an allergic reaction (hypersensitivity) to any of its ingredients before. This medicine is a 5% eye drop suspension.<br><br>Ask your doctor or pharmacist if you have any questions. |

## Reproduce

```
python -I scripts/generate.py --config configs/aushadhi-r1-qwen2pre.json --system prompts/system.txt --placement user --name aushadhi_4b_qwen2pre --rows eval/test_rows.jsonl --out-dir eval/predictions
python -I scripts/run_eval.py --name aushadhi_4b_qwen2pre
```
