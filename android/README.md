# Aushadhi for Android

The offline app for [Aushadhi 4B](../README.md). It runs the model on the phone's CPU with llama.cpp (build b12843,
the same build used for the evaluation). It has **no internet permission**.

It is for people who can't read medicine labels in English, or who don't always have internet access. They can read
what the label says in Kannada or Hindi, or in simpler English, right on their phone.

## What it does

- **Browse:** 204 medicines, A to Z, searchable. Pick a section (uses, dosage, warnings, ...) and a language.
  Long sections come in parts. The original label text is on the second tab.
- **My label:** paste text from any official label or leaflet. It is split the same way as the training data (up to 3
  pieces of up to 1,200 characters) and each piece is explained.
- **Scan:** take a photo or choose one from the gallery. Google ML Kit reads the text on the phone (Latin script only,
  so English labels). You check and edit the text, tick "I checked the text against the label", then explain it.
- **Ask:** type or speak a question about the section. The best-matching piece is picked by word overlap and can be
  changed. Unsafe personal questions are refused by the model.
- **Show in English:** for a Kannada or Hindi answer, a separate English answer from the same model (not a
  translation), so you can compare.

## Install

1. Install the APK from [Releases](https://github.com/A-shlesh/aushadhi/releases/tag/v1.0) (allow "install unknown apps" for your file manager).
2. Download `aushadhi-r1-qwen2pre-split-Q4_K_M.gguf` (2,741,244,416 bytes) from [Hugging Face](https://huggingface.co/ashlesh-shetty/aushadhi-4b)
   to Downloads. The original `aushadhi-r1-qwen2pre-Q4_K_M.gguf` works too.
3. Open the app and tap **Choose model file**. The app checks the size and sha256 (about a minute), then remembers
   the file. It reads the file where it is; nothing is copied.
4. Turn on airplane mode and use it.

Needs Android 13 or newer, an arm64 phone and about 6 GB of RAM or more (tested on 8 GB).

## Speed (Samsung Galaxy S23, 8 GB, 4 threads)

| Step | Time |
|---|---|
| Load the model (memory-mapped) | about 4 s |
| Read the fixed rules once at start (828 tokens), kept for every answer | about 60 s |
| Model's first word, with the saved rules (debug build) | 10 to 13 s (about 86 s without the saved rules) |
| Writing (debug build) | 4 to 7.7 tokens per second (lower when the phone is warm) |
| Whole answer, from tap to screen (shown after the answer guard checks it) | Hindi, 297 tokens: 97 s. Kannada, 511 tokens: 144 s |
| Release build, whole answer including reading the label | about 3 to 3.5 tokens per second (phone at 33 to 41 °C) |

The phone warms up after several answers in a row; battery temperature reached about 41 °C in testing.

## How it matches the training format

The prompt is built exactly as in training: `prompts/system.txt` (copied into the APK at build time), a blank line,
then the message from a Kotlin port of `scripts/user_message.py`. The ports of the message builder and the chunker are
checked byte for byte against Python output (`app/src/test`, fixtures from `scripts/make_app_fixtures.py`).

For My label and Scan there is no medicine name or section from a label, so the app uses `Medicine: Not given` and
`Section: Label text` unless you fill them in.

Sampling is the evaluation's: temperature 0.3, top-p 0.9, top-k 40, min-p 0.05, repeat penalty 1.05, seed 42, at
most 1,024 new tokens, context 4,096, thinking off.

## Safety in the app

- The model's own rules: restate the label only, refuse personal questions, end with "ask your doctor or pharmacist".
- An **answer guard** after the model: the exact closing line, the right script, and no number that is not in the
  label or the question. If it fails, the answer is not shown and the app says it could not verify it.
- A note under every answer that it is not medical advice, and for Kannada and Hindi that medical terms can be wrong.
- A scanned text must be checked by the user before it is explained.
- One prepared example (Paracetamol, Uses) has a recorded voice and is labelled "Prepared example, no clinical review".

## Permissions

Only `CAMERA` (Scan) and `RECORD_AUDIO` (speaking a question), each asked for when first used. `INTERNET` and
`ACCESS_NETWORK_STATE`, which ML Kit's libraries add, are removed in the manifest. Check:

```
aapt dump permissions app/build/outputs/apk/release/app-release.apk
```

Speech uses only on-device recognition and voices that need no network. Kannada speech uses bundled models (see
[`OFFLINE_SPEECH.md`](OFFLINE_SPEECH.md)).

## Build

Needs Android Studio (or the command-line SDK) with platform 36, NDK 29.0.13113456, CMake 3.31.6 and JDK 21, and the
[llama.cpp b12843 source](https://github.com/ggml-org/llama.cpp/archive/refs/tags/b12843.zip) unpacked at
`../tools/llama.cpp-b12843`.

```
python scripts/setup_speech.py          # once, from the repository root: fetches pinned speech models
cd android
./gradlew :app:testDebugUnitTest :app:assembleRelease
```

The release APK is signed with the local debug key (a hackathon build).

## Limits

- Scanning reads English text only; there is no Kannada or Hindi text recognition.
- Kannada and Hindi medical terms can be wrong; compare with the English label.
- A Kannada or Hindi answer takes about 1.5 to 2.5 minutes, and a long label is explained in pieces.
- The APK is about 290 MB because of the bundled speech models; the model file is separate (2.74 GB).
