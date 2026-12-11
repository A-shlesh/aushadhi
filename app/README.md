---
title: Aushadhi
emoji: 💊
colorFrom: green
colorTo: yellow
sdk: gradio
sdk_version: 6.33.0
app_file: app.py
pinned: false
short_description: Medicine labels explained in English, Kannada and Hindi
---

# Aushadhi · ಔಷಧಿ · औषधि

Official medicine labels explained in plain English, Kannada and Hindi by a 4B model that also runs offline on an
Android phone.

**Explains the official label only. Not medical advice.** Labels are US FDA labels; doses and brands can differ in
India. Kannada/Hindi explanations can contain wrong medical terms: check with your doctor or pharmacist.

## How to use
1. Pick a medicine (Indian name, US name in brackets), a label section and a language.
2. Optional: ask a question about that section. Personal questions (a double dose, giving it to a child, pregnancy,
   stopping it) get a polite refusal: the model only explains what the label says.
3. Kannada and Hindi outputs show an English version beside them: the same model explaining the same section in
   English (not a translation, so details can differ).

## Two paths
- **★ Test set (instant):** 101 label sections of 13 medicines that were never in training. These show the saved
  outputs of our frozen evaluation, and can be compared side by side with the untrained base model.
- **Live:** every other section of the 205 medicines is explained live on CPU by the final 4-bit GGUF
  (llama-cpp-python), with the same prompt and sampling as the evaluation. This is slow on a free CPU Space (see the
  status line for speed); results are cached.

## Model and results
Qwen3.5 4B fine-tuned with Adaption AutoScientist, merged and quantized to Q4_K_M (`qwen2` pre-tokenizer). On the
frozen test set, explanations passing all rule checks (numbers, warnings, script, format; not meaning) went from 38.9% (base) to 81.5%, and refusals of unsafe
questions from 8.9% to 100%. In a blind human comparison (one reader, 145 pairs, ties counted half) the trained model was preferred in 53.4% of pairs (English
40.6%, Kannada 58.3%, Hindi 61.2%). The checkers do not test meaning: Kannada and Hindi outputs can contain wrong
terms. Full results are in the app's "How it was built" panel.
