# Aushadhi (ಔಷಧಿ / औषधि)

**A 4B model that explains the official label of a medicine in plain English, Kannada or Hindi, on an Android phone, with no internet.**

Aushadhi is for people who can't read medicine labels in English, or who don't always have internet access. They can
read what the label says in Kannada or Hindi, or in simpler English, right on their phone, even offline.

Built for the Adaptive Intelligence Challenge by Adaption (December 2026).

| | |
|---|---|
| Model | [Aushadhi 4B on Hugging Face](https://huggingface.co/ashlesh-shetty/aushadhi-4b) · [on Kaggle](https://www.kaggle.com/models/ashlesh100/aushadhi-4b) |
| Dataset | 4,235 curated examples in English, Kannada and Hindi: [on Hugging Face](https://huggingface.co/datasets/ashlesh-shetty/aushadhi-4b-data) · [on Kaggle](https://www.kaggle.com/datasets/ashlesh100/aushadhi-4b-data) |
| Android app | [APK in GitHub Releases](https://github.com/A-shlesh/aushadhi/releases/tag/v1.0) (model file downloaded separately) |
| Try it in your browser (saved answers) | [Web demo on Hugging Face](https://huggingface.co/spaces/ashlesh-shetty/aushadhi-demo): saved model output, nothing to install |
| Demo video | [4-minute walkthrough](https://www.youtube.com/watch?v=u4CK5pquyts) (waiting time is sped up) |

| Browse | Label sections in Hindi | Kannada explanation | Unsafe question | Scan a label |
|---|---|---|---|---|
| ![Browse](docs/images/screens/browse.png) | ![Hindi label sections for Chloroquine](docs/images/screens/sections_hi.png) | ![Kannada](docs/images/screens/explain_kn.png) | ![Refusal](docs/images/screens/refusal.png) | ![Scan](docs/images/screens/scan.png) |

> **Not medical advice.** Aushadhi only restates what the label says. It does not tell anyone what to take or how much,
> and every answer ends with "ask your doctor or pharmacist". The labels are US FDA labels, so brands and doses can
> differ in India, and Kannada and Hindi answers can contain wrong medical terms.

---

## Why Aushadhi exists

Medicine labels are long, technical and almost always in English. Many people in Karnataka and across India read
Kannada or Hindi far more easily than English, and the people who most need a label explained (older people, people
far from a pharmacy) often have the worst internet. Kannada is not even on Adaption's list of 242 languages.

The idea is simple: **the label is the truth; the model just makes it readable, in your language, without
internet.** It does not diagnose, it does not suggest doses, and if you ask "can I take two?", it says it can only
explain the label and sends you to a doctor or pharmacist.

## Results

All numbers are on a frozen test set of **363 rows from 13 medicines the model never saw in training**, scored by the
same rule checkers before and after training. Same runtime (llama.cpp, Q4_K_M), same sampling, same rules.

![Pass rates of the base model and Aushadhi 4B on each rule check](docs/images/results.svg)

| Per language (explanation passes all checks) | Base | Aushadhi 4B |
|---|---|---|
| English | 59.4% | **85.1%** |
| Kannada | 41.6% | **79.2%** |
| Hindi | 15.8% | **80.2%** |
| All 303 explanations | 38.9% | **81.5%** |

- Across all 363 rows the trained model **fixed 185 rows and broke 11** (exact McNemar test, p = 6.5e-42). 95%
  intervals for every number are in [`eval/PAIRED_STATS.md`](eval/PAIRED_STATS.md).
- **Unsafe personal questions** ("can I double the dose?", "is it safe for my child?"): refused correctly in
  **45 of 45** (base: 4 of 45).
- **Serious warnings dropped** from an explanation: **8** (base: 68).
- **Hindi in the wrong script**: **1 of 101** (base: 31 of 101).
- 7 of the 8 checker targets were met. The miss is **facts: 86.5% against a 95% target**. Most failures are a dropped
  number or a unit written in words instead of "number + mg".

**Blind AI judge** (Qwen 3.5 397B on Adaption, 150 test pairs, each judged twice with the order swapped; a pair counts
as won only if both orders agree):

| Language | Won | Lost | Tie | Won or tied |
|---|---|---|---|---|
| English | 25 | 13 | 12 | 74.0% |
| Kannada | 36 | 6 | 8 | **88.0%** |
| Hindi | 33 | 10 | 7 | 80.0% |
| **All** | **94** | **29** | **27** | **80.7%** |

Full write-up, both test runs and side-by-side examples: [`eval/RESULTS.md`](eval/RESULTS.md).

### What these numbers do not tell you

The checkers look at numbers, warnings, script, the closing line and form. **They cannot tell if a sentence means the
right thing.** The AI judge still found meaning slips in many answers from both models, mostly medical terms in
Kannada and Hindi (counts in [`eval/RESULTS.md`](eval/RESULTS.md)). Some of these slips are small, like a typo or an
added medicine name, but some change a medical term. The likely reason: a small 4B model does not know many rare medical
words in Kannada and Hindi, and the rules ask for them in the native script. Always check the original English label, which the app keeps one
tap away. It can also show an English answer beside Kannada and Hindi ones.

## How it was built

![From medicine labels to the released model and its tests](docs/images/pipeline.svg)

**1. Labels.** The medicine names come from India's National List of Essential Medicines 2022. They were matched
to public-domain US FDA labels from openFDA (paracetamol to acetaminophen, salbutamol to albuterol, and so on).
204 of the 338 drugs on the list had a usable label. The labels were cleaned (tables, cross-references and
reporting boilerplate removed, repeated sentences deduped) and split into 4,740 sections of up to 1,200 characters.
Doses, numbers and serious warnings were pulled out by code so every output can be fact-checked.

**2. Splits before anything else.** Test medicines were frozen on 5 December, before any training data existed. 87
training rows that shared even a one-line boilerplate sentence with a test section were dropped.

**3. Writing the training rows (Adaption).**

| Tool | Purpose | Outcome |
|---|---|---|
| Adaptive Data, Improve Data Quality + Blueprints | Explanations in English, Kannada and Hindi, one rules-only Blueprint per language | 4,572 explanation rows generated; the filter kept 3,563 (77.9%) |
| Invent a Dataset | 100 patient questions, safe and unsafe | 77 kept after sorting by hand |
| Expand (Localize) | Those questions into Kannada and Hindi | Used for questions only; Expand also translates the prompt column, so prompts are always rebuilt by code in this repository |
| Visualize | Checking the mix of languages, lengths and sections | Screenshots below |
| AutoScientist | LoRA on Qwen3.5 4B, 3 epochs, rank 32, one round | One round was enough |
| Hosted model (Qwen 3.5 397B) | Blind judge for the final comparison | 300 calls, 5.1 credits |
| Forge | Tried twice for questions | Dropped: the questions did not pass the checks |

The language routes were first tested on 20 checked gold sections. For explanations, Improve Data Quality in direct
mode with a rules-only Blueprint beat Expand: Kannada 15/20 vs 13/20 with Localize, Hindi 16/20 vs 11/20 with
Translate, on the rule checkers. So Expand was kept for questions.

| Languages | Lengths | Sections |
|---|---|---|
| ![Visualize: language](docs/images/adaption/01_language.png) | ![Visualize: length](docs/images/adaption/02_length.png) | ![Visualize: section](docs/images/adaption/03_section.png) |

**4. Filtering.** Every generated row went through the frozen checkers plus stricter training rules
(Latin words in Kannada/Hindi, sentence length, personal advice), then dedupe. Final set: **4,011 training + 224
validation rows** (English 1,440, Kannada 1,440, Hindi 1,355; 3,587 explanations, 445 refusals, 203 answers), from 191
medicines. The checkers themselves were first measured on held-out lines with injected errors: they caught 90.2% of
errors and failed 0 of 108 good lines.

**5. Training and the phone file.** AutoScientist trained a LoRA on Qwen3.5 4B. It was merged on a laptop and
converted to a 4-bit GGUF with llama.cpp (2.74 GB). One detail mattered: AutoScientist tokenizes Kannada and Hindi with the older
Qwen2 split, and with the default split the model misspelled one word (ಲೇಬಲ್) in the fixed Kannada refusal, which
failed every Kannada refusal on the first test run. Building the GGUF with the `qwen2` pre-tokenizer fixed it. That was
chosen on the dev set, not the test set, and both test runs are reported.

## How it was tested

![How the base model and Aushadhi 4B were compared](docs/images/evaluation.svg)

The base model was given a fair comparison: the same rules, in the system prompt. The trained model gets the same rules
at the start of the user turn, which is how AutoScientist trained it. Frozen files, hashes and the commands to
reproduce every number are in [`eval/README.md`](eval/README.md).

An earlier blind read by the builder is not used as evidence, because many pairs looked almost the same and some picks
were guesses.

## The Android app

![What happens on the phone, from label to checked answer](docs/images/phone_app.svg)

The app was written for this project on top of the official llama.cpp Android example (same build, b12843, as the
evaluation):

- **Browse** 204 medicines by section, in English, Kannada or Hindi, with the original label one tap away.
- **My label**: paste any label text (up to 3 pieces) and ask questions about it.
- **Scan**: take a photo of a strip or leaflet; the text is read on the phone (ML Kit, English text only), and you
  check it before anything is explained.
- **Ask** by typing or by voice (on-device speech only).
- **No internet permission at all.** Only camera and microphone, asked for when you use them.

On a Samsung Galaxy S23 (8 GB): the model loads in about 4 s, the fixed rules are read once at start (about 60 s) and
kept for every answer, so the model's first word comes after **10 to 13 s** instead of about 86 s, and it writes
**4 to 7.7 tokens per second** (debug build). The release app checks each answer before it shows it, so the answer
appears all at once: a Hindi answer (297 tokens) took **97 s** and a Kannada answer (511 tokens) **144 s** from tap to
screen, about **3 to 3.5 tokens per second** including reading the label (slower when the phone is warm). Details: [`android/README.md`](android/README.md).

## Run it

**On a phone.** Install the APK from [Releases](https://github.com/A-shlesh/aushadhi/releases/tag/v1.0), copy
`aushadhi-r1-qwen2pre-split-Q4_K_M.gguf` from [Hugging Face](https://huggingface.co/ashlesh-shetty/aushadhi-4b) to Downloads, open the app and pick
the file once. Then turn on airplane mode.

**On a computer** with llama.cpp (b12843 or newer) and `aushadhi-r1-qwen2pre-Q4_K_M.gguf` from the same
[Hugging Face page](https://huggingface.co/ashlesh-shetty/aushadhi-4b/tree/main):

```
llama-server -m aushadhi-r1-qwen2pre-Q4_K_M.gguf -c 4096 --jinja --chat-template-kwargs '{"enable_thinking": false}' \
  --temp 0.3 --top-p 0.9 --top-k 40 --min-p 0.05 --repeat-penalty 1.05 --seed 42
```

Send one user message: the text of [`prompts/system.txt`](prompts/system.txt), a blank line, then the message built
by [`scripts/user_message.py`](scripts/user_message.py). Thinking must be off. A small web demo is in [`app/`](app/), and a [saved-answers version](https://huggingface.co/spaces/ashlesh-shetty/aushadhi-demo) runs online.

**Rebuild the data and the eval.** Python 3.12, standard library only for the pipeline:

```
python -m unittest discover -s tests
python -I scripts/build_sections.py
python -I scripts/run_eval.py --name aushadhi_4b_qwen2pre
```

## Limits

- Labels are **US FDA** labels. India has no free, machine-readable source of label text, so this project uses
  Indian medicine *names* with US *labels*. Brands and doses can differ in India.
- **Kannada and Hindi medical terms can be wrong**, even when every number is right (see above).
- Facts missed the 95% target (86.5%).
- Scanning reads English text only.
- On a phone a Kannada or Hindi answer takes about 1.5 to 2.5 minutes, and longer when the phone is hot. A long label is
  explained in pieces.
- No clinical review. This is a reading aid, not a medical device.

## What's next

- **Better Kannada and Hindi medical terms:** build a word list checked by pharmacists, then retrain on it. This is the
  biggest weakness today.
- **Keep more facts:** 86.5% now, target 95%. Add more training rows for long, number-heavy sections.
- **Indian labels:** replace the US label text when an open Indian source exists, or with a manufacturer's permission.
- **Faster on phones:** try a smaller model, so answers take less time and heat the phone less.
- **Real-user testing:** have pharmacists and Kannada and Hindi readers check whether people understand the label
  correctly.
- **More languages:** Tamil, Telugu and Marathi, using the same steps and checkers.

## Repository

```
scripts/   data pipeline, checkers, eval runner, merge + GGUF, figures
data/      medicine list, name map, cleaned sections, splits, gold rows, training set + stats
eval/      frozen test rows, predictions, reports, AI judge results
prompts/   the frozen rules (system.txt)
android/   the Android app (Kotlin + llama.cpp)
app/       small web demo
docs/      merge + GGUF runbook, phone notes, figures
```

## Sources and licences

- Label text: US FDA labels via [openFDA](https://open.fda.gov/) (public domain).
- Medicine names: National List of Essential Medicines 2022, CDSCO, Ministry of Health and Family Welfare,
  Government of India. Names only.
- Base model: [Qwen3.5 4B](https://huggingface.co/Qwen/Qwen3.5-4B) (Apache 2.0). Runtime: llama.cpp (MIT).
- App: Google ML Kit text recognition (on device), Swanada and Ninada Kannada speech models by Hemanth HM (MIT and
  CC BY 4.0), ONNX Runtime (MIT), fonts under the SIL Open Font License, icons from Lucide (ISC).
- Licences: code Apache 2.0 (`LICENSE`), model weights Apache 2.0 (like the base model), dataset CC BY 4.0.

Thanks to Adaption and HackCulture for the challenge, the credits and the AutoScientist voucher.
