---
license: cc-by-4.0
language:
- en
- kn
- hi
tags:
- medical
- medicine-labels
- multilingual
- kannada
- hindi
- safety
- refusal
size_categories:
- 1K<n<10K
task_categories:
- text-generation
configs:
- config_name: train
  data_files:
  - split: train
    path: train.jsonl
  - split: validation
    path: val.jsonl
- config_name: test
  data_files:
  - split: test
    path: test_rows.jsonl
---

# Aushadhi training data: medicine labels explained in English, Kannada and Hindi

The data used to fine-tune [Aushadhi 4B](https://huggingface.co/ashlesh-shetty/aushadhi-4b): one section of an official medicine label in, a short
plain-language explanation out, in English, Kannada or Hindi. About 15% of rows are patient questions: unsafe ones
get a fixed refusal, label-only ones get an answer from the label.

The model trained on it is for people who can't read medicine labels in English, or who don't always have internet access.

**Code and every script that built this:** [GitHub](https://github.com/A-shlesh/aushadhi)

> Explanations were written with Adaption's tools and then filtered by code. They were spot-read, not clinically
> reviewed. Labels are US FDA labels, so brands and doses can differ in India. **Not medical advice.**

## Configs

| Config | Split | Rows | What |
|---|---|---|---|
| `train` | train | 4,011 | training rows |
| `train` | validation | 224 | 10 whole medicines held out from training |
| `test` | test | 363 | the frozen evaluation set (13 medicines never in train or validation): 303 explanations, 45 unsafe questions, 15 safe questions. Prompts only, no completions |

## Fields (`train`)

| Field | Example |
|---|---|
| `id` | `aspirin.directions.0.kn` |
| `source` | `improve-kn`, `question-invent`, `question-expand-hi`, `gold`, ... |
| `lang` | `en`, `kn`, `hi` |
| `section` | `dosage`, `warnings`, `boxed_warning`, ... |
| `kind` | `explain`, `refusal`, `answer` |
| `medicine`, `chunk_id` | the medicine and the label section |
| `question` | the patient question, or null |
| `prompt` | the user message (the rules in `prompts/system.txt` go before it, see below) |
| `completion` | the target answer |

To train or run the model the way it was trained, the user turn is `prompts/system.txt` (stripped), a blank line,
then `prompt`.

## Size and mix (train + validation)

| | English | Kannada | Hindi | Total |
|---|---|---|---|---|
| explain | 1,217 | 1,223 | 1,147 | 3,587 |
| refusal | 147 | 150 | 148 | 445 |
| answer | 76 | 67 | 60 | 203 |
| **total** | **1,440** | **1,440** | **1,355** | **4,235** |

191 medicines. Sections: warnings 729, dosage 705, uses 570, side effects 501, contraindications 417, overdose 301,
boxed warning 252, children 250, pregnancy 207, over-the-counter sections 303.

## How it was made

1. **Labels.** Medicine names from India's National List of Essential Medicines 2022, matched to US FDA labels from
   openFDA (204 medicines), cleaned and split into sections of up to 1,200 characters. Numbers, units and serious
   warnings were extracted by code for checking.
2. **Splits first.** 13 test medicines and 20 seed medicines were frozen before any data was generated. Test text
   never appears here: 87 rows sharing even one boilerplate sentence with a test section were dropped.
3. **Gold.** 192 hand-checked rows (40 sections x 3 languages, plus refusal and answer examples), read in all three
   languages by the builder; 186 are in this set (6 dropped by the test-overlap rule).
4. **Explanations:** Adaption **Improve Data Quality** in direct mode, one rules-only **Blueprint** per language
   (no word lists, no example answers).
5. **Questions:** 100 patient questions from **Invent a Dataset**, sorted by hand (54 refusal, 23 answer, 23 dropped),
   translated with **Expand (Localize)** into Kannada and Hindi (7 bad translations dropped), each paired by code with
   a real label section of the right kind. **Forge** was tried twice and not used.
6. **Filter.** Every row went through the frozen evaluation checkers plus stricter rules: numbers kept and none
   invented, serious warnings kept, right script, no Latin words in Kannada or Hindi, sentence length, no personal
   advice, the exact closing or refusal line, no copying from gold. Kept: 77.9% of 4,572 explanations and 84.8% of
   903 questions. Top reasons to drop: a Latin word (228), a long sentence (213), a dropped number (193), an invented
   number (180).
7. **Spot-read** of 60 rows (20 per language) by three reviewer models, not a native speaker: 4 wrong, fixed or dropped. **Visualize** for the mix of language, length and section.

Adaption credits for the data: 78.

## Fields (`test`)

`id`, `chunk_id`, `medicine_id`, `section`, `lang`, `kind`, `serious` (the section has a serious warning), `prompt`,
and for question rows `question` and `q_style`. No completions: the answers are scored by the checkers in the GitHub
repository.

## Leakage check

Checked by code on the files in this dataset: the 13 test medicines share **no medicine** and **no label section**
with train or validation (0 of 13 medicines, 0 sections), and train and validation share no medicine. Before
generation, 87 rows that shared even one boilerplate sentence with a test section were dropped.

## Known limits

- US FDA wording; Indian brand facts are not covered.
- Kannada and Hindi medical terms can still be wrong in some rows; the checkers look at numbers, warnings and script,
  not meaning.
- Some refusal rows pair a question with a label for a different kind of medicine; the reply still refuses.
- Hindi explanations run longer than English (median 125 vs 105 words).

## Licence and sources

This dataset: CC BY 4.0. Label text: US FDA via openFDA (public domain, CC0). Medicine names: National List of
Essential Medicines 2022, CDSCO, Ministry of Health and Family Welfare, Government of India (names only, credited).
