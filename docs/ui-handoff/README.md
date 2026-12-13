# Aushadhi Android · Design handoff

## Prompt for the coding agent

> Implement the Aushadhi Android UI in the existing Kotlin and Jetpack Compose app. Read this handoff, inspect both PNGs at phone size and use tokens.json. Keep the solid Ink header on Browse, the cyan slash and Manrope Bold headings. Keep the reader quiet and white in light mode. Start with the directory → section picker → reader flow, then connect My label and Scan. Preserve the existing model picker, engine, prompt format, chunking tests and any newer work in the checkout. Use real local data and on-device inference. Treat these images as design references only. Build and test what you can, report which device flows you actually verified, and flag any unresolved issues.

## Reference screens

| [01 · Medicine directory](01-directory.png) | [02 · Label reader](02-reader.png) |
| --- | --- |
| ![Aushadhi directory, scrolled to Aspirin](01-directory.png) | ![Aspirin reading screen with original-label tab](02-reader.png) |

Each PNG is a **1080 × 2340 design render** of a 360 × 780 dp viewport at 3×, default font scale. The first shows the list scrolled within A. The second uses the reviewed English example `aspirin.do_not_use.0.en` from `data/gold/gold_explanations.jsonl`. The text is sample content. Never hardcode the answer or ship the test predictions as live results. Use Android's actual status and gesture insets. The time, battery, airplane icon and gesture bar belong to the OS.

The two screens define the visual direction. The remaining screens, transitions and dark theme below are proposed extensions. At small widths and large font scales, preserve the content and tap targets even where line breaks differ.

## Visual system

Use [tokens.json](tokens.json) for the complete size, line-height, spacing and colour values. Use dp for layout and sp for text. Keep Material 3 interaction behaviour, with explicit brand colours so wallpaper colours do not replace Ink.

| Role | Light | Dark |
| --- | --- | --- |
| Browse header and launch | `#213752` | `#213752` |
| Wordmark / slash | `#FFFFFF` / `#90D8EC` | Same |
| Background | `#FEFEFF` | `#121B26` |
| Primary / secondary text | `#192633` / `#596470` | `#F6F6FA` / `#BCC7D3` |
| Interactive text and selection | `#335A82` | `#9FC9EF` |
| Quiet field / divider | `#EDF2F7` / `#E0E3E6` | `#223042` / `#344151` |

Use flat surfaces, thin rules, 8 dp corners on fields and a single accent for interactive states. Keep cyan for the slash. Skip gradient heroes, decorative pills, coloured category icons, card grids, shadows and floating chat bubbles. Use short headings and sentence case.

### Type and assets

| Role | Typeface | Size / line height in sp |
| --- | --- | --- |
| Wordmark, section title | Manrope 700 | 24 / 32, 28 / 36 |
| Directory heading, toolbar title | Manrope 700 | 19 / 26, 18 / 24 |
| Tabs, language control | Manrope 600 | 15 / 22, 14 / 20 |
| Medicine, alias | Source Sans 3 600, 400 | 17 / 22, 15 / 20 |
| English prose | Source Sans 3 400 | 19 / 28 |
| ಕನ್ನಡ | Noto Sans Kannada 400 | 17 / 32 |
| हिन्दी | Noto Sans Devanagari 400 | 18 / 31 |

The main typeface is **Manrope Bold**. Source Sans 3 gives long passages more breathing room. Use script-specific Noto fonts for the language names too. Preserve combining marks, line spacing, Latin units, numbers and names in mixed-script text. Keep normal letter spacing in Indian scripts. Avoid uppercasing or synthesizing bold.

1. Copy the four TTF files in [fonts](fonts/) to `android/app/src/main/res/font/`. Register the actual variable `wght` values for each role in Compose, including 600 and 700. Keep width at its default. Use bundled resources with no network font provider. Retain the four accompanying OFL files in the distributed notices.
2. [drawable](drawable/) contains Android vector XMLs. The slash is original. The other 13 icons derive from [Lucide](https://lucide.dev/) and include a [license notice](LUCIDE-LICENSE.txt). Copy the vectors into `res/drawable/` as needed, preserve the notice and tint by role. Give the slash its native cyan on Ink. Render icons at 18–24 dp within 48 dp minimum interactive areas.
3. Font sources are [Manrope](https://fonts.google.com/specimen/Manrope), [Source Sans 3](https://fonts.google.com/specimen/Source+Sans+3), [Noto Sans Kannada](https://fonts.google.com/noto/specimen/Noto+Sans+Kannada) and [Noto Sans Devanagari](https://fonts.google.com/noto/specimen/Noto+Sans+Devanagari). The included files are from the corresponding families in the [Google Fonts repository](https://github.com/google/fonts/tree/main/ofl).

## Screen behaviour

### Launch and setup

Use the native splash with an Ink background and cyan mark. No timed intro, onboarding carousel or repeated splash on navigation. If no valid local model exists, offer **Choose model file** through the system picker. Show the required size, save URI access, check the known model metadata and show real verification progress. Accept both supported GGUF layouts in `ModelStore.KNOWN`. If access is lost, show **Choose again**. On a slow load, let the user read available source text and defer generation until ready.

### Browse

- Below the status inset, use a 56 dp toolbar with the slash and wordmark at left, **Offline** and a theme button at right. Default to the system appearance. Preserve the user's override and expose a way to return to System. Offline describes local processing, independent of airplane mode.
- Place a 48 dp search field in the same solid header, 16 dp from the sides, with 16 dp below. Give it a clear action when populated. Filter locally on the Indian name, US alias and parenthetical name. Keep the original display strings. Use case-insensitive matching and normalize whitespace for search only. Show **No matching medicines**, **Clear search** and a route to My label when empty.
- Keep **Medicines A–Z** and the language selector above the scrolling list. The selector changes the explanation language. Offer English, ಕನ್ನಡ and हिन्दी, remember the choice and keep it in sync with the reader. The source language stays unchanged.
- Group by initial with a pinned letter in the left gutter. Start names at x = 48 dp. Single-line rows have a 56 dp minimum, rows with aliases 74 dp. Show the alias only when useful. Preserve the full underlying name for prompts. Let long combinations wrap. Give the whole row one tap action. Key rows by medicine ID and preserve the query and scroll position on Back.
- Bottom bar order is **Browse · Scan · My label**. Equal widths, 64 dp plus safe inset. Use a 3 dp line and heavier label for the active destination. Hide this bar on the reader and during capture. Keep settings and About reachable from the header without adding another bottom tab.

### Medicine → section → reader

1. Open a plain section list with the medicine name and useful alias. Keep the order from the local asset, with prominent boxed warnings when present. Only show available sections. For multiple chunks expose **Part 1 of N** and a part picker. Do not silently discard later parts.
2. The reader uses a surface-coloured 56 dp toolbar. Put Back, medicine name, language and **Aa** in that order. For long names move the full name to a wrapping title below the toolbar. **Aa** toggles the larger reading sizes in the tokens, on top of system scaling.
3. Use two 49 dp text tabs, **Explanation** and **Original label**, with a 3 dp underline. Always allow instant inspection of the exact source chunk, even while generating. Store scroll positions separately. Tab changes must never start another generation. The source is a cleaned section excerpt. Avoid implying that it is the complete package leaflet.
4. Use 20 dp reading margins. Keep paragraphs intact and the doctor or pharmacist closing on its own line. Allow text selection. Show the source, active part, and the fixed safety copy below the result. For live results use **US label · Generated explanation**. Use **Your label** for pasted or scanned text. Never call user input an official FDA source.
5. Pin **Ask about this section** above the bottom inset with 16 dp side margins. Open an editable single-question sheet with visible medicine and part, **Ask** and **Cancel**. Keep the original explanation accessible. Send the selected chunk and question as one independent request. Never concatenate a chat history. Keep model refusals intact.
6. For Kannada and Hindi, show a brief translation caution near the answer and **Show in English** below it. Generate English only on request and label it as a separate explanation of the same source. Changing language must not relabel old text as the new language.

### My label and Scan

- **My label** has an optional medicine name, section picker, multiline English source field, output language and **Explain**. Keep the draft when navigating between tabs. Split long input using the existing chunker, stream in order and display real part counts. For a follow-up, suggest the most relevant part by word overlap and let the user change it.
- **Scan** uses a full-screen camera, capture frame, gallery option and retake. Ask for camera access when entering capture. On denial offer gallery and paste. Use bundled on-device Latin OCR for English packaging. Do not promise Kannada or Hindi OCR. Send recognised text to an editable review screen with the image accessible for comparison. Require **I checked the text against the label** before explaining. Clear the confirmation on edits. For unreadable scans, offer **Retake** or **Paste text**.
- Preserve a local-only workflow. Keep drafts, photos and questions out of logs and persistent history by default. Do not add analytics, remote inference or remote font loading.

### Generation, errors and trust

| State | Expected behaviour |
| --- | --- |
| Preparing | Use the engine's loading step. Show percentage only when measured. |
| Reading input | Show **Reading the label on this phone…** with elapsed time, Original label and Stop. Avoid invented countdowns. |
| Writing | Append text smoothly. Keep Stop reachable and the display awake. Respect a user's deliberate scroll position. Announce state changes to TalkBack, not every token. |
| Stopping | Request cancellation once, show **Stopping…** until the engine returns. Mark partial text incomplete. Offer Retry. |
| Complete | Show the result and source. Keep timing and tokens per second in an expandable details area. |
| Failed or too long | Preserve input and source. Suggest a shorter part, Retry or Choose model as appropriate. Never show a previous answer under a new medicine. |

Use this project safety footer verbatim, separate from generated text.

> Explains the official label only. Not medical advice. Labels are US FDA labels; doses and brands can differ in India. Kannada/Hindi explanations can contain wrong medical terms: check with your doctor or pharmacist.

About should identify Aushadhi, its offline model, the label sources, limitations and evaluation. Use `eval/RESULTS.md` together with `eval/preference_phase5_test.md`. Distinguish automated rule passes from human preference and translation accuracy. Before release, review the known Framycetin industrial label in the source data and exclude it from patient-facing results pending correction.

## Integration in this checkout

The Android tree was being developed during design handoff. Inspect the latest code before editing and keep working changes. Paths below are relative to the project root.

| Existing entry point | How to use it |
| --- | --- |
| `android/app/src/main/java/app/aushadhi/MainActivity.kt` | Compose entry point. At inspection it hosted engine diagnostics. Keep those accessible in debug builds. Add a theme and screen composables under the existing app package. |
| `data/Medicines.kt`, `data/ModelStore.kt` under that package | Load section data off the UI thread and reuse the local model URI, hash and size logic. The asset builder is `scripts/make_app_data.py`. |
| `core/Prompt.kt`, `core/Chunker.kt` | Reuse the frozen formatting and chunking. The build copies `prompts/system.txt`. Validate against `android/app/src/test/resources/fixtures.json`. |
| `android/lib/src/main/java/app/aushadhi/engine/LlamaEngine.kt` | Observe `EngineState`, start only when ready and collect `GenEvent.PromptRead`, `Text` and `Done`. Use `stop()` and the existing prefix cache. The current flow reports measured tokens/sec at completion. A live rate needs real token-count events. |

Keep one active request and associate it with the source ID or draft revision, section, part, language and question. Ignore superseded events. Retain UI state across rotation without rerunning generation. Preserve prompt bytes, inference settings and model choices. No model or raw label dataset is included in this design pack.

## Acceptance checks

- Compare both screens at 360 × 780 dp. Also test narrow screens, landscape and large system text. No cropped names, Kannada marks, Hindi vowel signs, warnings, keyboard-covered buttons or hidden final lines.
- Match the screenshots at normal scale and allow accessible reflow. Keep touch targets at least 48 dp. Give icon buttons spoken names, announce selected states and avoid duplicate row narration. Respect reduced motion. Use short 100–220 ms transitions otherwise.
- Search by both names, clear the query, open Aspirin → Do not use, switch original/explanation repeatedly, change languages and text size, then go back to the same scroll position.
- Test airplane mode after setup, model access loss, Stop during input and output, rotation, permission denial, no OCR text, a long pasted label and a personal question that should trigger refusal.
- Verify the merged APK permissions omit Internet access. Run Kotlin fixture tests and a debug build. Report simulated versus device-tested flows and attach matching on-device screenshots when available.
