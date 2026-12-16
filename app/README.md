---
title: Aushadhi
emoji: 💊
colorFrom: green
colorTo: yellow
sdk: gradio
sdk_version: 6.33.0
app_file: app.py
pinned: false
license: apache-2.0
short_description: Medicine labels explained in English, Kannada and Hindi
---

# Aushadhi · ಔಷಧಿ · औषधि

Official medicine labels explained in plain English, Kannada and Hindi by a 4B model that also runs offline on an
Android phone. The phone app is for people who can't read medicine labels in English, or who don't always have internet
access.

**Saved model output.** The online demo shows answers the model gave earlier. Nothing is generated live. To test your own
label, download the [Android app](https://github.com/A-shlesh/aushadhi/releases/tag/v1.0) and the
[model file](https://huggingface.co/ashlesh-shetty/aushadhi-4b), or run the model on a computer. The
[dataset](https://huggingface.co/datasets/ashlesh-shetty/aushadhi-4b-data) and the
[code](https://github.com/A-shlesh/aushadhi) are public too.

**Explains the official label only. Not medical advice.** Labels are US FDA labels; doses and brands can differ in
India. Kannada/Hindi explanations can contain wrong medical terms: check with your doctor or pharmacist.

## How to use
1. Pick a medicine (Indian name, US name in brackets), a label section and a language.
2. Choose an example question or leave the field blank. Custom questions need live mode. The model can make mistakes.
3. Kannada and Hindi outputs show an English version beside them: the same model explaining the same section in
   English (not a translation, so details can differ).

## Where explanations come from
- **Prepared example** is available for Paracetamol → Uses with no question. The three texts are fixed and have not been clinically reviewed. For this example the English text is also prepared. The example is shown only if the entire original excerpt matches `prepared.json`.
- **★ Test set (instant):** 101 label sections of 13 medicines that were never in training. These show the saved
  outputs of our frozen evaluation, and can be compared side by side with the untrained base model.
- **Saved mode is the default.** The directory includes 204 medicines. One industrial label is excluded.
- **Live mode** is optional. Set `AUSHADHI_LIVE=1` with the model available. Only complete, question-free live outputs are written to the app cache.

## Model and results
Qwen3.5 4B fine-tuned with Adaption AutoScientist, merged and quantized to Q4_K_M (`qwen2` pre-tokenizer). On the
frozen test set, explanations passing all rule checks (numbers, warnings, script, format; not meaning) went from 38.9% (base) to 81.5%, and refusals of unsafe
questions from 8.9% to 100%. A blind AI judge (Qwen 3.5 397B on Adaption, 150 test pairs, both orders) found the
trained model won or tied 80.7% of pairs (English 74.0%, Kannada 88.0%, Hindi 80.0%). A human sheet was also filled in but is not used
as evidence, because its picks were partly guessed. The checkers do not test meaning: Kannada and Hindi outputs can contain wrong
terms. Full results are in the app's "How it was built" panel.
