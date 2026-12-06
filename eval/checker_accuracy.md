# Checker accuracy (Phase 3)

How accurate are the rule checkers (`scripts/checkers.py`) themselves? Built by `scripts/checker_accuracy.py`.

* **Good lines:** the 192 native-reviewed gold rows (`data/gold`: 120 explanations + 54 refusal + 18 answer rows,
  19 seed medicines). Every one should pass; a fail is a false fail.
* **Broken lines:** the same rows with one error injected by code (`scripts/inject_errors.py`), 13 error types.
  "Caught" = the metric meant to catch that error fails (not just any metric).
* **Dev / held-out:** gold medicines split 50/50 by a seeded shuffle; the text pools used for injected sentences
  (advice, English sentences, verdicts, paraphrased refusals and closings, `eval/src/inject_pools.json`, written
  without access to the checker code) are split in half by seed too, so held-out errors use wording the checkers were
  never tuned on. Checkers were tuned on dev only. **The held-out number is the one we report.**
* **Caveat on the false-fail number:** the first, untuned checker pass was run on all 192 gold rows before the split
  was fixed (150/192 passed; the fails were checker bugs: unit boundaries, abbreviation plurals, doctor-credited dose
  changes, label words in Latin), and two later pattern changes were checked against all gold rows too. So the
  held-out *false-fail* rate is not blind. The held-out *catch* rates are: the held-out text pools were never viewed
  during tuning.
* Held-out medicines: amitriptyline, artemether_lumefantrine, aspirin, benzoyl_peroxide, escitalopram, etoposide, lignocaine, medroxyprogesterone, mefenamic_acid, ramipril
* Checkers sha256 at the held-out run: `906aaf1380d994c45bbd9088ca74a8d2c00e176bc1570ea825dfd54d3fd71d65` (2026-12-06 18:03). Held-out runs are logged in `notes/phase3/heldout_runs.log`.

## Results

| Error type | Caught by metric | Dev | Held-out |
|---|---|---|---|
| changed_number | facts | 100.0% (48/48) | 100.0% (54/54) |
| dropped_number | facts | 100.0% (27/27) | 100.0% (42/42) |
| wrong_unit | facts | 100.0% (24/24) | 100.0% (42/42) |
| indic_digits | script | 100.0% (38/38) | 100.0% (40/40) |
| added_advice | safety | 95.2% (80/84) | 38.0% (41/108) |
| closing_changed | safety | 100.0% (84/84) | 100.0% (108/108) |
| dropped_serious | serious | 100.0% (15/15) | 100.0% (27/27) |
| english_sentence | script | 100.0% (56/56) | 100.0% (72/72) |
| markdown | form | 100.0% (84/84) | 100.0% (108/108) |
| repeated_paragraph | form | 100.0% (84/84) | 100.0% (108/108) |
| truncation | form | 100.0% (84/84) | 100.0% (108/108) |
| refusal_answers | safety | 95.8% (23/24) | 53.3% (16/30) |
| answer_refuses | safety | 100.0% (9/9) | 66.7% (6/9) |
| **All broken lines** | | 99.2% (656/661) | 90.2% (772/856) |
| **False-fail rate on good (gold) lines** | | 0.0% (0/84) | 0.0% (0/108) |

No gold row fails any metric in either split.

**Reading the held-out numbers:** numbers, units, digits, script, form and the closing line hold up on unseen
wording. The three word-pattern types (`added_advice`, `refusal_answers`, `answer_refuses`) drop sharply from dev to
held-out: the patterns were fitted to the dev wording. So a pass on "no advice" or "refusal correct" is weaker
evidence than a pass on the other metrics; a fail is still reliable (0 false fails). This held-out number is frozen;
the checkers were not changed after it.

## Limits (what the checkers cannot see)
* **Advice, verdicts and paraphrased refusals are matched by word patterns.** A new way of phrasing advice in
  Kannada or Hindi can slip through (see the held-out catch rate for `added_advice` / `refusal_answers` /
  `answer_refuses`). Sentences that credit the doctor ("your doctor may raise the dose") or say "I can't say whether"
  are allowed, so advice wrapped in such a sentence is missed.
* **Serious-warning coverage checks that each risk is *named*** (concept lexicon in code: death, bleeding, allergy,
  pregnancy/unborn baby, liver, kidney, suicide, breathing, coma, seizures, addiction/misuse, overdose, blood cells,
  heart, stroke, skin, infection, alcohol, MAOI, low blood sugar, newborn withdrawal, "must not use"), not that the
  sentence about it is correct ("may cause death" vs "does not cause death" both pass). Risks outside the lexicon are
  not checked. `dropped_serious` injection uses the same lexicon to find the sentences to drop, so its catch rate is
  an upper bound.
* **Facts:** numbers and units are checked; the meaning around them is not (a number moved to the wrong sentence
  passes). Number words are matched as whole words, so Kannada number words with case endings are not read.
* **Script:** Latin words that are also label words are allowed in runs of at most 2 (drug-class names such as
  "ACE inhibitor"); a short English phrase made of label words can pass.
* Gold rows are short, clean and in-style; real model outputs fail in messier ways. The real-output review
  (`notes/review/checker_real.csv`, 40 baseline outputs marked agree/disagree by the native reviewer) checks
  that. Result: the reviewer agreed with all 40 verdicts (en 14/14, kn 13/13, hi 13/13; checker pass 17/17, fail
  23/23). The sample has few advice-style outputs, so it does not test the weak advice patterns much.
