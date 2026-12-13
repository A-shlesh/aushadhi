# Aushadhi voice demo

## Show it in under a minute

1. Open Browse and type **paracetmol**. The suggestion count sits beside the title. The preparation line tracks the current stage while the directory remains usable.
2. Open **Paracetamol → Uses**. Start in Kannada or Hindi. Point out the prepared example label. Open Source to compare the English passage. Return to the example and tap Listen. Use Stop audio to end playback.
3. The language menu on Browse changes the interface. The language menu inside the reader changes only the reading session. Playback ends when you switch the answer or leave the app.
4. Show a separate live interaction once the model is ready. Open a multi-part source, select a passage, and confirm the passage in Ask. Explain this part is available separately if no general explanation exists.

## Ask by voice

Open a section, tap **Ask a question**, and select English, ಕನ್ನಡ or हिन्दी next to the mic. The chosen language covers dictation and the answer for this reader session. The app language stays unchanged. Tap Speak and grant microphone access if you want to dictate. Wait for the listening message, ask one short question, then pause or choose Done speaking. Check the text, especially medicine names, numbers and negatives. Tap Ask only after checking the question and confirming the selected source part when required.

**Read aloud** starts selected after successful dictation. Uncheck it to keep the answer silent. Typed questions can also opt in. When a completed answer passes the app’s basic checks, playback includes a spoken AI caution. These checks cannot establish medical accuracy. Stopped, incomplete and blocked answers are never spoken. If an answer fails, the phone can speak a short status message. After the first question, Answers shows the latest exchange. Open Earlier questions to revisit the rest. Explanation and Source remain separate.

- Dictation uses Android’s on-device recognizer. Aushadhi does not save microphone recordings. Android can require a language download. Only request it on a suitable connection. Typing stays available.
- New question replies use an installed phone voice marked offline for the chosen language. The app sends no question, answer or audio to ElevenLabs. The three bundled examples remain separate. Their playback does not establish support for generated answers.
- A phone may support speaking a language but lack dictation for it, or vice versa. Check both before a demonstration. Language availability varies by device, engine and installed packs.
- Try a non-personal question about the public Uses excerpt. Examples include “What does this label say about fever?”, “ಜ್ವರದ ಬಗ್ಗೆ ಈ ಲೇಬಲ್ ಏನು ಹೇಳುತ್ತದೆ?” and “इस लेबल में बुखार के बारे में क्या लिखा है?”

## What runs locally

The prepared public example has recorded audio and works without the language model. Questions require the local model. Android looks for a matching bundled MP3 and otherwise requests a matching installed voice marked offline by the phone’s speech engine, preferring an Indian locale. A missing voice leaves the text readable and shows a localized message. Test the chosen phone and pronunciation before presenting. The app itself has no internet permission.

The text is bound to the exact public excerpt and language in `app/prepared.json`. The examples have not been clinically reviewed. Have bilingual reviewers check the text and pronunciation before public use. The wording checks on live output are narrow and can miss errors or hide valid answers. The 363 frozen model comparisons are unchanged.

## Bundled ElevenLabs audio

All three recordings are present in the shared offline build. Replays use no credits. Share the verified APK, and keep the project directory and local credentials private. See the [live voice pilot plan](live-voice-pilot.md) for the separate proposed online service.

## Optional ElevenLabs build step

Run from the repository root. A normal build and the preview below make no ElevenLabs requests.

```powershell
python -B scripts/make_narration.py
```

The three default clips total 934 input characters. The tool checks the text against a fixed hash and the bundled public source. It has no path for user input, scans, questions or live answers. It skips existing files. Keep credentials out of Git, Gradle, Android resources, deployment files and chat.

For a future paid run, set `ELEVENLABS_API_KEY` in the ignored `.env` file at the project root. A shell value takes precedence. Keep `.env` out of any shared folder archives. Optional `ELEVENLABS_VOICE_KN`, `ELEVENLABS_VOICE_HI` and `ELEVENLABS_VOICE_EN` select voice IDs. Choose voices suitable for each language. The fallback ID is the example from the [speech API](https://elevenlabs.io/docs/api-reference/text-to-speech/convert). Check the voice and account availability first. [Eleven v3](https://elevenlabs.io/docs/overview/models/) is selected for all three languages.

Only the following command requests paid generation. Check the preview before using it.

```powershell
python -B scripts/make_narration.py --generate
```

Listen to every MP3 in `android/app/src/main/assets/narration/` before rebuilding. Keep only the approved clips there. Moving a clip out of the directory allows regeneration for that language. A changed text invalidates the old filename. Run the build in a separate shell without credentials.

```powershell
Set-Location android
java -classpath gradle/wrapper/gradle-wrapper.jar org.gradle.wrapper.GradleWrapperMain --offline :app:assembleDebug :app:testDebugUnitTest :app:lintDebug
```

From the repository root, verify the actual APK before handing it out. This checks all three filenames, byte-for-byte equality, uncompressed storage for Android playback and absence of a bundled .env file. It makes no API requests.

```powershell
python -B scripts/make_narration.py --verify-apk android/app/build/outputs/apk/debug/app-debug.apk
```

## Device regression checklist

- With an installed voice, confirm the language and pronunciation and try rapid start, stop and replay. Check backgrounding, switching languages and opening Ask during playback.
- Without the matching voice, confirm that Listen explains what is missing and does not switch languages.
- After adding any recordings, confirm that the recorded voice label appears and the audio matches the visible text.
- Check the Hindi search heading and the ATRA row at large font sizes. Confirm a source-only question on part eight starts just one request.
