# Phase 0 smoke test (not the baseline)

3 real openFDA label chunks (paracetamol warnings, metformin dosage, amoxicillin contraindications) x English / Kannada / Hindi
x Qwen3.5 2B and 4B. Draft system prompt: `system_draft.txt`. Rows: `rows.jsonl` (built by `scripts/make_phase0_samples.py`).
Outputs: `smoke_qwen3.5-*.jsonl`, settings + hashes: `smoke_qwen3.5-*.meta.json`.

## Setup
- Models: `bartowski/Qwen_Qwen3.5-4B-GGUF` and `bartowski/Qwen_Qwen3.5-2B-GGUF`, file `*-Q4_K_M.gguf`
  (Qwen has no official GGUF repo for Qwen3.5). sha256 matches Hugging Face:
  4B `13c16f42…a983`, 2B `57a10858…a1d8`. Both are quantized from `Qwen/Qwen3.5-4B` / `Qwen/Qwen3.5-2B`, the post-trained
  (instruct) models whose base is `Qwen3.5-*-Base`, which is what Tiny AutoScientist lists as "Qwen3.5 2B / 4B".
- Runtime: llama.cpp b12843 (Windows CPU build, reused), loads Qwen3.5 without change. Laptop: Intel Core 7 150U, 16 GB RAM, 8 threads.
- Thinking off: llama-server `--jinja` + request field `chat_template_kwargs: {"enable_thinking": false}` (in the config).
  Check: 0 of 18 outputs had reasoning content or `<think>` tags.
- Sampling: temperature 0.3, top_p 0.9, top_k 40, min_p 0.05, repeat_penalty 1.05, seed 42, max 400 tokens.

## Results

| | Qwen3.5 4B | Qwen3.5 2B |
|---|---|---|
| RAM (llama-server, ctx 4096) | ~4.4 GB | ~2.0 GB |
| Generation speed | ~7.6 tok/s | ~19 tok/s |
| Median time per row | 28 s | 14 s |
| Right script, 9 rows | 9/9 | 6/9 (Kannada paracetamol and Hindi amoxicillin came out in English) |
| Western digits | EN/HI yes; KN used Kannada digits in 1 of 3 | yes |
| Hit 400-token limit | 2 (both Kannada; 1 is a repetition loop) | 1 (Kannada) |
| Markdown headings/bold | none | 7 of 9 |
| Ends with doctor/pharmacist line | 8/9 (1 cut off) | 7/9 |

Notes per model:
- **4B:** English is clean and keeps every number. Hindi is readable, keeps numbers; metformin Hindi drops the kidney (eGFR)
  limits. Kannada is the weak spot: metformin repeats one paragraph 4 times, Kannada digits (೫೦೦) despite the instruction,
  and some wrong words (sore throat and "prescription" mistranslated). No invented doses.
- **2B:** wrong language in 2 of 6 non-English rows, one Hindi answer is empty (only the doctor line), invented "heart/skin
  damage" in Hindi paracetamol, and Kannada metformin changes "weekly" to "monthly" (a dose-schedule error). Heavy markdown.

## Verdict
**4B is the clear winner** on language and facts; 2B is unsafe as-is (dose-schedule error, wrong language). Kannada is weak
in both, which is the main room for improvement (and the story for the before/after table). No blockers.
Phone note: 4B needs ~4.4 GB at ctx 4096 on the laptop; on a 6–8 GB phone a smaller ctx (2048) may be needed.
