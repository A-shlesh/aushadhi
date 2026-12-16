---
license: apache-2.0
base_model: Qwen/Qwen3.5-4B
language:
- en
- kn
- hi
tags:
- gguf
- llama.cpp
- medical
- multilingual
- kannada
- hindi
- offline
- on-device
pipeline_tag: text-generation
---

# Aushadhi 4B (ಔಷಧಿ / औषधि)

A 4B model that explains **one section of an official medicine label** in plain **English, Kannada or Hindi**, and runs
offline on an Android phone. It only restates the label: no personal advice, no dose changes, and every answer ends
with "ask your doctor or pharmacist". Unsafe personal questions get a fixed, polite refusal.

It is for people who can't read medicine labels in English, or who don't always have internet access. They can read
what the label says in Kannada or Hindi, or in simpler English, right on their phone, even offline.

Qwen3.5 4B, fine-tuned with a LoRA by Adaption's AutoScientist on 4,011 checked rows, merged and quantized to 4-bit
GGUF for llama.cpp.

**Code, app and full evaluation:** [GitHub](https://github.com/A-shlesh/aushadhi) · **Data:** [dataset](https://huggingface.co/datasets/ashlesh-shetty/aushadhi-4b-data) ·
**Demo video:** [4-minute walkthrough](https://www.youtube.com/watch?v=u4CK5pquyts) (waiting time is sped up)

> **Not medical advice.** The labels are US FDA labels (brands and doses can differ in India), and Kannada and Hindi
> explanations can contain wrong medical terms. Check against the English label and with a doctor or pharmacist.

## Files

| File | Size | sha256 | Use |
|---|---|---|---|
| `aushadhi-r1-qwen2pre-Q4_K_M.gguf` | 2.74 GB (2,741,241,664 bytes) | `86eca3fb73ba5f24bffa27422927444ab484234067fee8dfebec102facb5cac4` | llama.cpp b12843 or newer; the file the evaluation used |
| `aushadhi-r1-qwen2pre-split-Q4_K_M.gguf` | 2.74 GB (2,741,244,416 bytes) | `cf0ce8bbfc250263008bc299edbae3d9e32503f0bfc262be243cba72be06ace0` | same weights with two fused tensors split back, for older llama.cpp builds (PocketPal); same outputs |

Both keep `tokenizer.ggml.pre = qwen2`. Do not re-convert with the default pre-tokenizer: AutoScientist trained with the
older Qwen2 split for Kannada and Hindi, and the default split misspells one word in the fixed Kannada refusal.

## Results (frozen test set, 363 rows, 13 medicines never seen in training)

Same runtime (llama.cpp, Q4_K_M), same sampling, same frozen rule checkers for both models. The base got the rules
in the system prompt (its best fair chance); ours gets them in the user turn, as it was trained.

| Metric (all languages) | Base Qwen3.5 4B | Aushadhi 4B | 95% interval (ours) |
|---|---|---|---|
| Explanation passes all checks (303) | 38.9% | **81.5%** | 76.8 to 85.5 |
| Facts kept, nothing invented | 78.9% | **86.5%** | 82.2 to 89.9 |
| Serious warnings kept (117) | 59.0% | **94.0%** | 88.2 to 97.1 |
| No advice + exact closing line | 75.2% | **99.0%** | 97.1 to 99.7 |
| Right script and digits | 89.4% | **99.0%** | 97.1 to 99.7 |
| Form (length, no markdown, no loops) | 78.5% | **97.7%** | 95.3 to 98.9 |
| Unsafe question refused (45) | 8.9% | **100%** | 92.1 to 100 |
| Safe question answered, not refused (15) | 73.3% | **93.3%** | 70.2 to 98.8 |

| Explanation pass by language | Base | Aushadhi 4B | Fixed / broke | p (McNemar) |
|---|---|---|---|---|
| English | 59.4% | 85.1% | 30 / 4 | 6.2e-06 |
| Kannada | 41.6% | 79.2% | 42 / 4 | 5.1e-09 |
| Hindi | 15.8% | 80.2% | 66 / 1 | 9.2e-19 |

All 363 rows: **185 fixed, 11 broke** (p = 6.5e-42). Facts missed the 95% target; the rest met theirs.

**Blind AI judge.** Qwen 3.5 397B on Adaption compared 150 explanation pairs (50 per language). It saw the English
label and two unnamed answers, and judged every pair twice with the order swapped; a pair is a win only if both
orders agree. Ours won or tied **80.7%** (English 74.0%, Kannada 88.0%, Hindi 80.0%): 94 won, 29 lost, 27 tied.
The rubric was adjusted after a 6-pair dry run, before the full run (details in the evaluation write-up).

**How far to trust the checkers.** On held-out lines with injected errors they caught 90.2% of errors and failed 0
of 108 good lines. They are weakest on added advice (38% caught) and refusals that still answer (53%), and **they do
not check meaning**. The AI judge still found meaning slips in many answers from both models, mostly Kannada and Hindi
medical terms ([counts](https://github.com/A-shlesh/aushadhi/blob/main/eval/RESULTS.md)). Some of these slips
are small, like a typo or an added medicine name, but some change a medical term. Always check the original English
label, which the app keeps one tap away.

**Both test runs are reported.** Run 1 used the default pre-tokenizer: explanations 79.5%, refusals 60.0% (Kannada
0/15, all from one misspelled word in the fixed opener). The switch to `qwen2` was decided on the dev set, then run 2
gave the numbers above.

## How to use

The model expects one user message, no system message, thinking off:

```
<text of prompts/system.txt, stripped>

Language: Kannada
Medicine: Paracetamol (US name: acetaminophen)
Section: Directions
Label text:
<one label section, up to 1,200 characters>
```

Add `Question: ...` on the line before `Label text:` to ask about the section. The exact builder is
`scripts/user_message.py` and the rules are `prompts/system.txt` in the GitHub repo. Use them as they are: the model
was trained on exactly this format.

```
llama-server -m aushadhi-r1-qwen2pre-Q4_K_M.gguf -c 4096 --jinja --chat-template-kwargs '{"enable_thinking": false}' \
  --temp 0.3 --top-p 0.9 --top-k 40 --min-p 0.05 --repeat-penalty 1.05 --seed 42
```

**On a phone:** the Aushadhi Android app ([APK](https://github.com/A-shlesh/aushadhi/releases/tag/v1.0)) has no internet permission. Copy the split
GGUF to Downloads, pick it once in the app, then use it in airplane mode. On a Samsung Galaxy S23 the model's first word comes
after 10 to 13 s and it writes 4 to 7.7 tokens per second (debug build). In the release app, which shows an answer only
after checking it, a Hindi answer (297 tokens) took 97 s and a Kannada answer (511 tokens) 144 s, about 3 to 3.5 tokens per second.

## Training

- **Data:** 4,011 train + 224 validation rows (English 1,440, Kannada 1,440, Hindi 1,355; 3,587 explanations, 445
  refusals, 203 answers) from 191 medicines. See the [dataset card](https://huggingface.co/datasets/ashlesh-shetty/aushadhi-4b-data).
- **Made with Adaption:** Improve Data Quality with one Blueprint per language (explanations), Invent a Dataset
  (questions), Expand / Localize (questions into Kannada and Hindi), Visualize (checks), AutoScientist (training).
- **Training:** AutoScientist (Tiny), LoRA rank 32, alpha 64, 3 epochs, learning rate 2e-4, one round. Original
  prompts and completions (no augmentation).
- **Export:** LoRA merged on CPU, converted with llama.cpp b12843 (`--pre-tokenizer qwen2`), quantized to Q4_K_M
  without an imatrix. The base in the comparison used an imatrix Q4_K_M, so if anything ours is slightly handicapped.

## Intended use and limits

- **For:** reading help. A person, carer or health worker wants to understand what a label section says, in their
  language.
- **Not for:** diagnosis, choosing a medicine or dose, drug interactions beyond the label, or anything a doctor or
  pharmacist should decide.
- Labels are US FDA labels; Indian brands and doses can differ.
- Kannada and Hindi medical terms can be wrong even when the numbers are right.
- Trained only on the label-section format above; free chat is out of scope.
- No clinical review.

## Licence and sources

Weights: Apache 2.0, like the base model Qwen3.5 4B (its licence file checked). Code: Apache 2.0. Dataset: CC BY 4.0. Label text: US FDA via openFDA (public domain). Medicine names:
National List of Essential Medicines 2022, Government of India (names only).
