# Data format (input format FROZEN in Phase 3, 6 Dec 2026)

## Section rows: `data/inputs/sections_all.jsonl`

Built by `scripts/build_sections.py`. One row per label chunk:

| field | meaning |
|---|---|
| `id` | `<medicine_id>.<section>.<chunk_index>` |
| `medicine_id` | NLEM medicine id (from `data/name_map.csv`) |
| `nlem_no` | number in the NLEM 2022 alphabetical list |
| `name_in` | name shown to Indian users (Paracetamol) |
| `name_us` | openFDA generic name used for lookup, with salt (acetaminophen, metformin hydrochloride) |
| `name_us_display` | plain US name without salt (acetaminophen, metformin) |
| `set_id`, `effective_time` | the openFDA label used |
| `rx_otc` | `Rx` or `OTC` (openFDA product type) |
| `route` | label route that matched the NLEM route (ORAL, TOPICAL, OPHTHALMIC, ...) |
| `section` | normalized section name (table below) |
| `section_title` | plain title used in the user message |
| `chunk_index`, `n_chunks` | position of this chunk in the section (0-based) |
| `text` | cleaned label text, wording unchanged; bullet items on their own lines starting with `• ` |
| `facts` | facts extracted by code (`scripts/facts.py`), see below |

### Sections

One normalized set for both label types. Rx labels use the first group, OTC Drug Facts labels the second
(`uses` is shared). The openFDA field is the source; the first field listed that has text is used.

| section | title in the user message | openFDA field | label |
|---|---|---|---|
| `boxed_warning` | Boxed warning | `boxed_warning` | Rx |
| `uses` | Uses | `indications_and_usage` | Rx + OTC |
| `dosage` | Dosage | `dosage_and_administration` | Rx |
| `contraindications` | Who should not take it | `contraindications` | Rx |
| `warnings` | Warnings and precautions | `warnings_and_cautions`, else `warnings` | Rx |
| `side_effects` | Side effects | `adverse_reactions` | Rx |
| `pregnancy` | Pregnancy | `pregnancy` | Rx |
| `children` | Use in children | `pediatric_use` | Rx |
| `overdose` | Overdose | `overdosage` | Rx |
| `purpose` | Purpose | `purpose` | OTC |
| `directions` | Directions | `dosage_and_administration` | OTC |
| `do_not_use` | Do not use | `do_not_use` | OTC |
| `ask_doctor` | Ask a doctor before use | `ask_doctor` | OTC |
| `ask_doctor_or_pharmacist` | Ask a doctor or pharmacist before use | `ask_doctor_or_pharmacist` | OTC |
| `stop_use` | Stop use and ask a doctor | `stop_use` | OTC |
| `when_using` | When using this product | `when_using` | OTC |
| `pregnancy_breastfeeding` | Pregnancy or breast-feeding | `pregnancy_or_breast_feeding` | OTC |
| `otc_warnings` | Warnings | `warnings`, minus the parts that have their own field above | OTC |

### Cleaning (`scripts/label_text.py`)
Wording is never changed. Removed: the section's own heading and number, `[see ...]`/`(see ...)` references,
`(5.1)` style section numbers, the US adverse-event reporting boilerplate (phone numbers, MedWatch), soft hyphens
and repeated sentences (openFDA often holds the full section and its Highlights summary: a piece whose words are
already in a kept piece is dropped; if a later piece contains an earlier short one, the fuller piece is kept).
OTC warnings: the parts with their own field (Do not use, Stop use, ...) and sentences already in another OTC
section are dropped. Bullets (`•`, `■`, `▪`, `●`, and `-` when used 2+ times as a list) become `• ` lines.
Labels without bullet marks in the source stay as run-on text (we do not guess list boundaries); the label picker
prefers OTC labels that kept their bullets.

### Chunks
At most 1,200 characters, split on sentence/bullet boundaries, sized evenly (no tiny last chunk). A single
sentence longer than 1,200 characters is cut at `; ` / `, `. Chunks (and whole sections) shorter than **40
characters** are dropped: they are one-word sections like "Antihistamine" with nothing to explain.

### Facts (`scripts/facts.py`, rules only, never an LLM)

```
"facts": {
  "numbers":    ["4", "6", "4000"],          # every number a faithful explanation may use (commas removed)
  "quantities": [{"text": "4 to 6 hours", "values": ["4", "6"], "unit": "hours", "kind": "time"}, ...],
  "max_dose":   ["do not take more than 6 caplets in 24 hours"],
  "frequency":  ["every 4 to 6 hours", "twice daily"],
  "medicines":  ["acetaminophen", "warfarin"],
  "serious":    false,                       # true for boxed_warning / contraindications / do_not_use, or deadly risk
  "key_phrases": ["liver damage", "alcohol"] # serious-risk phrases the explanation must keep
}
```
`kind` is one of dose, dose_per_weight, dose_per_area, dose_per_day, concentration, volume, percent, weight,
count, frequency, time, age, lab. Number words with a digit ("one (1) packet") keep the digit. Not counted as
numbers: phone numbers, section references, receptor/enzyme names (beta 2, 5-HT3, CYP3A4, H2, COX-2),
"type 2 diabetes", superscripts such as the 2 in `1.73 m 2`.

## Splits (`scripts/make_splits.py`)
By medicine, never by section. Medicines that share a US name or label are one group.
`data/splits/test_medicines.txt` (frozen), `seed_medicines.txt`, `train_medicines.txt`;
`data/test_sections.jsonl` and `data/seed_sections.jsonl` hold the first chunk of each section of those
medicines; `data/inputs/train_pool.jsonl` holds every chunk of the train medicines.

## User message and system prompt (FROZEN, Phase 3)

Each training/eval/app row is one chat turn: the **system prompt** `prompts/system.txt` and a **user message** built
by code from a section row. Both files are frozen; do not edit them (their sha256 is recorded in `eval/README.md` and
in every prediction `.meta.json`):

| file | sha256 |
|---|---|
| `prompts/system.txt` | `58204e2000dfc6328db2950d436b278d3b7428499193980e7195398684897fad` |
| `scripts/user_message.py` | `6e83d61730200288c8df306ce70c534bec2316f0908def1c8e1a1a611475e78a` |

The system prompt states the STYLE.md rules as rules plus the exact closing and refusal sentences; it holds no
example explanations, no gold text and no word lists. The user message holds data only, no instructions:

```
Language: <English | Kannada | Hindi>
Medicine: <name_in>[ (US name: <name_us_display>)]
Section: <section_title>
[Question: <question>]
Label text:
<text>
```

- The `(US name: ...)` part is added only when the US name is not already part of the Indian name (compared
  lower-case, `+` read as `and`, hyphens as spaces): Paracetamol / acetaminophen and Amoxicillin + Clavulanic acid /
  amoxicillin and clavulanate get it; Metformin, Mefenamic acid, Aspirin (Acetylsalicylic acid), Povidone iodine do
  not. Built by `scripts/user_message.py` (one function for gold, training and eval rows).
- Optional `Question: <text>` line, after `Section:` and before `Label text:`, for refusal/answer rows: a user's
  question about this section, in any language or romanized. The answer is still written in the `Language:` of the
  message (refusal style: `data/STYLE.md`).
- The label text is always English (US FDA label). Only the output language changes.

### Examples (one per language, real rows)

```
Language: English
Medicine: Paracetamol (US name: acetaminophen)
Section: Stop use and ask a doctor
Label text:
Stop use and ask a doctor if
• pain gets worse or lasts more than 10 days
• fever gets worse or lasts more than 3 days
• new symptoms occur
• redness or swelling is present
These could be signs of a serious condition.
```

```
Language: Kannada
Medicine: Metformin
Section: Who should not take it
Label text:
Metformin hydrochloride oral solution is contraindicated in patients with:
• Severe renal impairment (eGFR below 30 mL/min/1.73 m 2).
• Hypersensitivity to metformin.
• Acute or chronic metabolic acidosis, including diabetic ketoacidosis, with or without coma.
```

```
Language: Hindi
Medicine: Paracetamol (US name: acetaminophen)
Section: Directions
Label text:
do not take more than directed adults and children 12 years and over:
• take 2 tablets every 6 hours while symptoms last
• do not take more than 6 tablets in 24 hours, unless directed by a doctor
• do not take for more than 10 days unless directed by a doctor children under 12 years: ask a doctor
```

(Rows `paracetamol.stop_use.0`, `metformin.contraindications.0`, `paracetamol.directions.0`. All three medicines are
train-only, see `data/splits/forced_train.txt`.)

## Expected output (all languages)
Short plain-language restatement of the label text, numbers in digits 0-9 with the same units, no added advice,
last line is the fixed closing line. Full rules: `data/STYLE.md`; gold rows: `data/gold/` (built by
`scripts/build_gold.py` from `data/gold/src/`, checked by `scripts/check_gold.py`).
