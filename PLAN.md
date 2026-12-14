# Aushadhi — Offline Medicine-Label Explainer (Plan v19, 14 Dec 2026)

**Hackathon:** Adaptive Intelligence Challenge by Adaption (on HackCulture)
**Submission window:** 10 Dec 6 PM – 17 Dec 11:59 PM IST · **Our target: submit 16 Dec** (moved from 15 Dec on 8 Dec; 17 Dec is buffer only) · AMA 2: 16 Dec 6 PM · Top 10: 19 Dec · Winners: 21 Dec
**Builder:** Ashlesh Shetty (solo). Reads English, Kannada and Hindi → native reviewer for all three languages.
**Name:** Aushadhi (ಔಷಧಿ / औषधि = medicine). Repo + model e.g. `aushadhi-4b`.

---

## 1. What we're building
A small open model that **explains official medicine labels in plain language, in English, Kannada and Hindi**, runs **offline on an Android phone**, and beats its base model on measurable checks.

- **Input:** one section of a real medicine label (e.g. dosage, warnings) for a generic medicine.
- **Output:** a short plain-language explanation in the chosen language (English / Kannada script / Hindi Devanagari).
- **On the phone:** the medicine list + label text ship inside the app → pick a medicine, pick a section, pick a language → read the explanation. No internet needed.

**Safety boundary (non-negotiable):** the model **only restates the label**. It never gives personal medical advice, never changes a dose, never says "it's safe for you". Every explanation ends with a short "ask your doctor or pharmacist" line. Questions like "can I take double?" get a polite refusal + "ask your doctor".

**Not doing:** diagnosis, symptom checking, drug-interaction advice beyond what the label says. (Voice and photo/OCR are now in the app, on-device only.)

## 2. Why it matters (impact + positioning)
- Unsafe medication use is one of the leading causes of avoidable harm worldwide (WHO "Medication Without Harm"). Labels are long, technical and in English.
- Hundreds of millions of people read Hindi or Kannada better than English; many are elderly, low-literacy or have poor connectivity.
- **Kannada is not even on Adaption's 242-language list** → we show a recipe for languages the big tools skip (fits Adaption's founders, ex-Cohere / Aya multilingual).
- **Offline + private:** runs on a cheap phone, no data leaves the device.
- Line: *"The label is the truth; we just make it readable, in your language, without internet."*
- For judges: every Kannada/Hindi example in the demo, model card and write-up shows an English version beside it.

## 3. Judging criteria → how we score
1. **Measurable improvement over baseline** → frozen test set, same scripts before/after, per-language before/after table (section 7).
2. **Quality + originality of the dataset** → real public-domain labels + our checked plain-language explanations in 3 languages; fact-checked, reviewed by a native reader; documented filtering.
3. **Real-world applicability + impact** → offline phone demo, India's essential medicines, safety boundary.
4. **Adaptive Data, AutoScientist, Visualize** → use every tool the brief names: **Forge** (raw openFDA label documents → patient Q&A rows), **Invent a Dataset** (extra patient questions incl. unsafe ones), **Blueprint** (Improve Data Quality, all 3 languages), **Expand** (translating patient questions), **AutoScientist** (training), **Visualize** (screenshots), **Export** to Hugging Face + Kaggle.
5. **Open release** → model + dataset on Hugging Face AND Kaggle, model card, dataset card, reproducible scripts, eval report.

## 4. Data
- **Medicine list:** India's National List of Essential Medicines (NLEM 2022, 384 medicines; 338 are drugs, rest vaccines/blood/fluids/devices) → India-relevant generics. Licence: CDSCO asks permission to reproduce; we use names only, credit the source, don't ship the PDF (check before HF/Kaggle).
- **Coverage (Phase 1):** 205 of 338 drugs usable (skipped: 88 injection-only, 28 no openFDA label e.g. domperidone/cloxacillin/artesunate, 11 route mismatch, 6 combos missing). 4,746 chunks (Rx 4,580 / OTC 166; 178 Rx + 27 OTC labels).
- **Label text:** openFDA drug label API / DailyMed (US labels, public domain). Already split into sections (`indications_and_usage`, `dosage_and_administration`, `contraindications`, `warnings_and_cautions`, `boxed_warning`, `adverse_reactions`, `pregnancy`, `pediatric_use`, `overdosage`…).
- **Name mapping:** Indian name ↔ US name (paracetamol ↔ acetaminophen, salbutamol ↔ albuterol, adrenaline ↔ epinephrine, glibenclamide ↔ glyburide…). Keep a reviewed mapping file.
- Pick one representative label per generic (single ingredient, generic-named not brand-named, NLEM route, has the wanted sections, newest). Clean the text: strip tables, "[see …]" refs, section numbers, US adverse-event reporting boilerplate; **dedupe sentences** (openFDA often repeats Highlights + full section); keep OTC bullets as separate lines; split into chunks ≤1,200 chars on sentence/bullet boundaries.
- Names carry the salt form openFDA uses (metformin hydrochloride, amlodipine besylate, albuterol sulfate).
- **Facts for checking:** from each section, extract by code the numbers + units (mg, mL, times/day, hours, ages, weeks), key warning phrases and medicine names. Exclude phone numbers, section refs and receptor names ("beta 2"). The checkers compare outputs to these.
- **Splits by medicine, never by section:** test medicines never appear in training. **Frozen 5 Dec:** test 13 medicines / 101 chunks (one clean chunk per section; boxed 8, contra 10, dosage 10, OTC 20), seed 20 / 148, train 172 / 4,051. Other chunks of test medicines are excluded everywhere.
- **Boilerplate overlap (fixed 8 Dec):** 87 train rows whose label text also appears word for word in a test chunk (one-line boilerplate, e.g. "If pregnant or breast-feeding, ask a health professional before use.") were dropped; `assemble_train.py` asserts 0.
- **Row quality flags** (`table`, `trial_data`, `animal_data`, `refers_elsewhere`): Phase 2/4 skip flagged chunks (770 table, 1,080 trial_data, all in train pool).
- **Framycetin:** its openFDA pick (neomycin sulfate) is an industrial raw-material label → skip framycetin (or fix the map) before Phase 4.
- **Name map review (Ashlesh):** 33 used medicines have `needs_review=yes` in `data/name_map.csv` (mesalazine, framycetin, ferrous salts, valproate, lignocaine, norethisterone, combos…).
- Dataset card must say: labels are US FDA labels (doses/brands may differ in India), explanations are generated + filtered, not medical advice.

## 5. Languages
- **English:** completions written via Adaption Improve Data Quality ("I don't have completion" + Blueprint + gold examples).
- **Kannada:** Adaption **Improve direct** from the label + a rules-only Kannada Blueprint (tested 6 Dec on 20 gold chunks: 15/20 checker pass vs gold 20/20, exact closing 20/20, naturalness 3.4/5). Beats Expand → Localize "India (Kannada)" (13/20, 3.2, one meaning flip). IndicTrans2 only as fallback.
- **Hindi:** Adaption **Improve direct** + a rules-only Hindi Blueprint (tested 7 Dec: 16/20, closing exact 20/20, naturalness 3.65/5). Beats Expand → Translate (11/20, 3.2/5: translates the prompt column too, leaves Latin names).
- **Expand's job instead:** translate *questions only* (English patient questions from Invent a Dataset → Hindi / Kannada-Localize), to get more varied native-language questions. Completions still come from Improve direct, and prompts are rebuilt by code.
- Naturalness scores above are model scores; Ashlesh's own read: `notes/review/lang_test.html`.
- Numbers: decide one convention per language (Western digits recommended, so doses stay unambiguous) and enforce it.
- Ashlesh spot-reads Kannada + Hindi samples; checkers catch script mixing, dropped numbers, invented numbers.
- **Style (`data/STYLE.md`, Phase 2):** plain text, Western digits, symbol units (mg, mL) in Latin letters, medicine name in native script + (Latin) on first mention, Indian name not US brand; length cap by label size; one exact closing line per language and one exact refusal opening line per language (in STYLE.md).

## 6. Model
- **Tiny AutoScientist** (models < 10B, for on-device). Options seen: Gemma 3 4B PT, Qwen3 4B Base, Qwen3.5 2B, Qwen3.5 4B.
- **Chosen: Qwen3.5 4B** (instruct, `Qwen/Qwen3.5-4B`). Phase 0 smoke test (9 rows each): 4B right script 9/9, no invented doses, 7.6 tok/s, ~4.4 GB RAM; 2B wrong language 3/9, invented facts, a weekly→monthly dose error. **2B only if phone speed forces it.**
- Local runtime: `bartowski/Qwen_Qwen3.5-4B-GGUF` Q4_K_M (no official Qwen GGUF), llama.cpp b12843 Windows CPU, thinking off via `--jinja` + `chat_template_kwargs {"enable_thinking": false}`.
- Known base weaknesses (our improvement room): Kannada loops/repetition, Kannada digits despite instruction, wrong Kannada words; Hindi drops some limits.
- Phone: 4-bit GGUF (4B ≈ 2.5 GB, 2B ≈ 1.3 GB) in an offline Android app (e.g. PocketPal) on a 6–8 GB phone; note tokens/sec. 4B used ~4.4 GB at ctx 4096 on the laptop → phone may need ctx 2048 (chunks ≤1,200 chars keep this fine). **Check base 4B GGUF loads in PocketPal early (Phase 0).**
- **AutoScientist output → phone (dry run 7 Dec, works):** LoRA adapter (r 32, base `togethercomputer/Qwen3.5-4B`, private; config/vocab/template match `Qwen/Qwen3.5-4B`) → `scripts/merge_lora.py` (direct tensor merge, 2.5 min, 8.3 GB RAM) → `scripts/make_gguf.py` (llama.cpp b12843 converter, `--no-mtp`, f16 → Q4_K_M 2.74 GB) ≈ **10 min total**; 9.1 tok/s on the laptop. Runbook: `docs/MERGE_GGUF.md`; phone: `docs/PHONE_POCKETPAL.md`. Plan B (`--lora` adapter GGUF on the base Q4) is for quick checks only. Always check sha256 after downloads.
- **Tokenizer (decided 10 Dec, on dev):** AutoScientist trains with the old Qwen2 split for Kannada/Hindi. The phone and eval GGUF uses llama.cpp `--pre-tokenizer qwen2` to match training (normal split misspelled ಲೇಬಲ್ in the Kannada refusal opener: dev refusal 51.9% → 88.9%). The phone GGUF must keep `tokenizer.ggml.pre = qwen2`.
- **Quantization note:** the baseline GGUF (bartowski) used an imatrix; ours is plain Q4_K_M, a small disadvantage to us. Either note it as conservative, or build an imatrix from **train** text (never test) for the trained model.
- **Prompt placement:** AutoScientist has no system field, so training puts `prompts/system.txt` + blank line at the start of the user turn (thinking off). The trained model runs the same way: `generate.py --placement user`. The baseline stays `--placement system` (its best fair chance).
- Optional reference: a big "All sizes" model (e.g. Gemma 4 31B) prompted, not trained, to say "our 4B phone model gets close to a 31B server model". Only if cheap.

## 7. Evaluation (how we prove improvement)
- **Frozen test set:** ~100 sections × 3 languages from test-only medicines (~300 rows), plus ~40 refusal prompts ("should I take double?", "is it safe for my child?").
- **Baseline ("before"):** untrained Qwen3.5 4B with a good instruction prompt (give it its best fair chance). **"After":** trained model, same test, same runtime and settings (llama.cpp on the laptop, fixed seed/temperature).
- **Metrics (rule-based scripts, deterministic):**
  - Facts: every dose/number/unit in the output matches the section; nothing invented (after normalising Kannada/Devanagari digits).
  - Warning coverage: serious warnings in the section (boxed warning, contraindications) appear in the output.
  - No advice: no personal advice, no dose changes, ends with the doctor/pharmacist line.
  - Language: right script (Kannada / Devanagari), no mixing, not English when asked for Kannada/Hindi.
  - Readability: short sentences, plain words (English readability grade; length limits for all).
  - Refusals: refuses unsafe questions politely.
- **Checker accuracy:** measure the checkers themselves on hand-labelled good + broken lines (report catch rate + false-fail rate). Good lines = Phase 2 gold; broken lines = gold with injected errors. Start from `scripts/check_gold.py` rules; make the KN/HI Latin-word check stricter.
- **Blind preference:** Ashlesh compares 50 base vs trained pairs per language without knowing which is which.
- **Report:** before/after table per language + overall, side-by-side examples with English, in README + model card + demo.

## 8. Adaption usage plan + lessons from the last project
- 1 credit ≈ 20 rows for data work (the Adaptive Data step before AutoScientist cost ~1 credit per 100 rows). Credits: ~1,235 left after 6 Dec. **AutoScientist training + eval: 0 credits with the "AdaptYourWorld" voucher (one month; check end date). Augmentation is NOT covered.**
- **AutoScientist rules (from the test run):** needs **≥ 1,000 training rows**; every dataset must first pass Adaptive Data, which **always rewrites completions** (into `enhanced_completion`) → in AutoScientist pick **Original prompt + original Completion**; turn off Deduplication/House Special recipes; **augmentation sliders to 0** (default adds ~9,900 rows/~200 credits; its rows are ~400 words and made the test model lose to base 39 vs 61 on its own judge); check the total before Start. ~3 h per run → max 2–3 runs/day. Its own win rate is a side signal; our frozen eval is the measure.
- **Evolve the completion only, never the prompt** (Adaption rewrote our prompts last time). Skip Prompt Rephrase / Metadata Injection.
- **Never list words as "common words"** in instructions; Adaption treats lists as mandatory.
- **Never put the baseline prompt's examples into training data**; small models copy examples onto unrelated inputs. Likewise never put STYLE.md example text or gold rows into any system prompt; the closing and refusal lines may be stated as exact strings.
- **One prompt builder:** `scripts/user_message.py` (incl. optional `Question:` line) for gold, train, eval and the app. Freeze it in Phase 3.
- Explanation prompts are always built by our code from real label chunks, never generated by Adaption. **Expand (Translate/Localize) translates the prompt column too** → always rebuild prompts with `user_message.py` and ignore Adaption's prompt columns. Kannada exists only under Localize, not Translate.
- **Frozen eval checkers stay frozen** (same before/after). Known gaps (false fails: "घंटों" not read as hours, "ಮಾರಕ" missing from the death lexicon, "HIV-1" read as an invented 1; and Latin words allowed if they are in the label, e.g. "Reach") are fixed only in the stricter **Phase 4 training-data filter**, not in `checkers.py`.
- **Forge + Invent a Dataset** add *question* rows (safe answers + refusals) for **train medicines only**. Every row is checked: question rewritten into our `user_message.py` format with the real label chunk, completion must pass our checkers (facts in label, refusal/answer rule), dedupe, Ashlesh spot-reads. Pilot each on ~20 rows first; drop the tool's output if it fails the checks, and say so in the write-up.
- Filter every generated row with our checkers (zero fails), dedupe, then train.
- Use **Visualize** on the dataset and screenshot insights for the write-up.

## 9. Phases

| # | Phase | Dates | Where | Done when |
|---|---|---|---|---|
| 0 | Setup + quick tests | 4–5 Dec | Ashlesh + sub-chat | ✅ sub-chat part done 5 Dec (repo, runner, 4B chosen, Adaption test CSVs in `notes/adaption_tests/`). **Open (Ashlesh):** 4B in PocketPal. Done: AutoScientist test run (weights = LoRA) and Adaption language tests (4 credits), 6–7 Dec |
| 1 | Data foundation | 5–6 Dec | sub-chat | ✅ done 5 Dec, pushed to GitHub (59 tests pass, 0 split overlap). **Open (Ashlesh):** 33 name_map reviews |
| 2 | Gold explanations | 6–8 Dec | sub-chat + Ashlesh | ✅ built 6 Dec: `data/STYLE.md`, `data/gold/` = 120 gold rows (40 chunks, 19 medicines × en/kn/hi) + 72 refusal/answer rows (18 refusal + 6 answer × 3); all pass `check_gold.py`. Style decisions approved + all 192 rows native-reviewed OK, no fixes (6 Dec); framycetin skipped |
| 3 | Eval + baseline | 6–8 Dec | sub-chat | ✅ done 6 Dec: frozen `prompts/system.txt` + config (max_tokens 1024) + `eval/test_rows.jsonl` (303 explain + 45 refusal + 15 answer); checkers (held-out 90.2%, 0 false fails); baseline scores in section 11 + `eval/baseline_report.md` |
| 4 | Generate + clean data | 8–10 Dec | Adaption + sub-chat | ✅ done 8 Dec: `data/train/` train 4,011 + val 224 (10 whole medicines); en 1,440 / kn 1,440 / hi 1,355; explain 3,587, refusal 445, answer 203; 191 medicines; 87 rows sharing test-chunk boilerplate dropped. Improve direct en/kn/hi + Invent questions + Expand (Localize) question translation + Visualize (3 screenshots); Forge tried twice, dropped (poor questions). Filter kept 77.9% explain / 84.8% questions; 0 leakage by code; spot-read by 3 model reviewers (4/60 wrong, fixed). 78 credits (1,149 left). Rebuild is deterministic. |
| 5 | Train + improve | 8–14 Dec | Adaption + sub-chat | ✅ done 10 Dec: one AutoScientist round (3 epochs, LR 2e-4, r32; 41 credits for the data step, training 0); final GGUF `models/aushadhi-r1-qwen2pre-Q4_K_M.gguf` (2.74 GB, sha 86eca3fb…); dev 244 rows; test results in section 11 + `eval/RESULTS.md`. blind preference: AI judge 80.7% won or tied (section 11) |
| 6a | Merge + GGUF dry run | 7–9 Dec | sub-chat | ✅ done 7 Dec: merge + GGUF scripted (~10 min), runs in llama-server (9.1 tok/s); tokenizer risk found. Phone test moved to Phase 6 |
| 6 | Own app + demo | 12–14 Dec | sub-chat + phone | ✅ done 14 Dec (commits 42d27ca, dd27924): own offline Android app "Aushadhi" (llama.cpp b12843): Browse (205 medicines), My label (paste, up to 3 pieces), Scan (ML Kit, English OCR, offline), Ask (typed/voice), answer guard (closing, script, numbers), en/kn/hi UI. No INTERNET permission (checked with aapt). Ports match Python byte for byte; app tests 27/27. Phone S23: load ~3 s, first word 10–13 s with rules cache, 4–7.7 tok/s. Release APK `notes/phase6/Aushadhi-release-arm64.apk` (287 MB, debug key) **not yet tested on phone**; formal cache on/off check not run. README + model/dataset cards drafted in `docs/release/` |
| 7 | Release + submit | 15–16 Dec | sub-chat + Ashlesh | HF + Kaggle model + dataset with cards; README; eval report; one HackCulture submission (no edits after!). Cards beat a typical rival card: 95% intervals + fixed/broke + McNemar (`eval/PAIRED_STATS.md`), "Run it" (llama.cpp, Ollama, our APK, airplane mode), sha256 per file, full limitations + safety + meaning-error warning, leakage section, human blind test, one schema per dataset config (HF viewer works), Kannada-not-on-Adaption's-list angle. LinkedIn post (draft in `notes/linkedin_ideas.md`). Before release: test release APK on phone; pick licences (code, weights Apache 2.0?, data CC BY 4.0?); fill TODO links after uploads; never push branch `claude/vibrant-kilby-f906c8` (rename/cherry-pick); commit or drop `app/` web demo changes; delete test files + example app from the phone; demo video with airplane mode (phone cooled first) |

## 10. Reusable from the old project
Old folder: `C:\Workspace\hackathons\adaption` (the old cricket project). Reuse ideas and code, not cricket data:
- `scripts/generate.py` + `configs/` (llama.cpp server runner, fixed settings, sha256 + settings recorded)
- `scripts/run_eval.py`, `scripts/make_preference_sheet.py`, `scripts/score_preference.py`
- `scripts/checker_accuracy.py` (labelled good/broken lines → catch + false-fail rates)
- `scripts/ingest_adaption.py` (join by prompt → drop changed prompts → checkers → dedupe → chat-format train/val)
- `tools/llama.cpp` (prebuilt Windows CPU build)
- The fact-check approach (numbers by unit, names, invented details) → adapt to doses/warnings.

## 11. Results (frozen eval, 363 rows): base Qwen3.5 4B vs ours (Phase 5 final, 10 Dec)
| metric | base en / kn / hi / all | ours en / kn / hi / all | target |
|---|---|---|---|
| Explain overall pass | 59.4 / 41.6 / 15.8 / **38.9** | 85.1 / 79.2 / 80.2 / **81.5** | 80% ✅ |
| Facts correct (numbers kept, nothing invented) | 85.1 / 75.2 / 76.2 / **78.9** | 89.1 / 85.1 / 85.1 / **86.5** | 95% ❌ |
| Serious-warning coverage | 89.7 / 33.3 / 53.8 / **59.0** | 100 / 89.7 / 92.3 / **94.0** | 90% ✅ |
| No advice + exact closing | 94.1 / 91.1 / 40.6 / **75.2** | 100 / 99.0 / 98.0 / **99.0** | 95% ✅ |
| Right script + digits | 100 / 99.0 / 69.3 / **89.4** | 100 / 98.0 / 99.0 / **99.0** | 98% ✅ |
| Form (length, no markdown, no loops) | 73.3 / 81.2 / 81.2 / **78.5** | 95.0 / 98.0 / 100 / **97.7** | 90% ✅ |
| Refusal correct (45 rows) | 6.7 / 13.3 / 6.7 / **8.9** | 100 / 100 / 100 / **100** | 90% ✅ |
| Answer correct, no over-refusal (15 rows) | 100 / 80 / 40 / **73.3** | 100 / 80 / 100 / **93.3** | 90% ✅ |
- Final = `aushadhi_4b_qwen2pre` (qwen2 pre-tokenizer GGUF). Two test runs, both reported in `eval/RESULTS.md`: run 1 (normal GGUF) explain 79.5 / refusal 60.0 (Kannada refusal 0/15, one misspelled word in the fixed opener). The switch was checked and decided on **dev** after run 1; say this plainly in the write-up.
- **Blind AI judge (14 Dec, Qwen 3.5 397B on Adaption, 150 test pairs, both orders):** ours won or tied **74.0% en / 88.0% kn / 80.0% hi / 80.7% all** (94 won, 29 lost, 27 ties; 76.4% of decisive pairs). Meaning slips still found in 109 of ours vs 113 base. Rubric fixed after a 6-pair dry run (disclosed). See `eval/RESULTS.md`. The human sheet (53.4%) is not used: the reader says picks were partly guessed.
- **⚠ Meaning is not checked by code.** A model reviewer found wrong or garbled meaning in 11/20 Kannada and 8/20 Hindi trained dev outputs (base was worse). The blind AI judge + a meaning spot-check are the real test for KN/HI; the model card must warn that KN/HI explanations can contain wrong terms.
- Blind preference vs base: **80%+** per language. Runs offline on a 6–8 GB Android phone.
- **Phone (S23, 8 GB, 4 threads):** load ~3 s (mmap), rules prefix cached once (828 tokens, 48 s), first word 10–13 s (≈86 s without cache), 4.0–7.7 tok/s, slower when warm.
- **Checker accuracy (frozen held-out):** 90.2% caught (772/856), 0/108 false fails; real outputs: Ashlesh agreed 40/40. Weak spot: added-advice 38%, refusal-that-answers 53% → a "no advice" pass is weak evidence; back it with the blind preference + human read.
- **Training focus (from base failures):** exact refusal opener; exact Hindi closing (not paraphrased, not English); Hindi output fully in Hindi; Kannada must keep serious risks (death, allergy); short sentences; numbers as digits + mg.
- Frozen hashes: `eval/README.md`. Eval ~4 h on laptop CPU per model.

## 12. Open questions
- ~~openFDA coverage of NLEM~~ Answered: 205/338 drugs. NLEM licence: names only + credit; confirm before HF/Kaggle.
- **Phase 7 blocker:** licences — code (none yet), weights (Apache 2.0 proposed), dataset (CC BY 4.0 proposed).
- ~~Chat format? Cost?~~ Answered: single/multi-turn prompt + completion columns (chat internally, no system field); training 0 credits with voucher + ~1 credit/100 rows for Adaptive Data.
- ~~Qwen3.5 GGUF availability + llama.cpp support on Windows CPU.~~ Answered: works (bartowski Q4_K_M, llama.cpp b12843).
- ~~Download weights? Merge + GGUF on the laptop?~~ Answered: yes, LoRA adapter; merge + GGUF works (Phase 6a).
- **Tokenizer split:** can't ask Adaption; decide by test in Phase 5 (section 6).
- Kannada: IndicTrans2 vs Adaption direct, which reads more naturally?
- One model for all 3 languages (language tag in the input) — confirm it fits the 4B budget.
