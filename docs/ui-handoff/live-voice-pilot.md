# Aushadhi public voice pilot

## Current boundary

The signed offline build plays bundled ElevenLabs recordings for Paracetamol → Uses in English, Kannada and Hindi. Everyone who installs this build gets the same files, including on devices with no suitable system voice. Replay needs no account, network or credit. Changing the phones’ system voice does not change these recordings. The phone voice remains a fallback on playback failure. The offline build has no internet permission.

The rest of this document describes a proposed opt-in pilot. The live service is off. No backend, public endpoint, live key quota or cloud consent UI is active.

## What a user would see

1. Prefer bundled playback, then any matching audio in the current session. No prompt, server request or charge for either.
2. Offer **Listen online** only for a completed public directory explanation in the selected reading language. Keep the experimental AI warning visible. Do not offer cloud speech for photos, OCR, pasted labels, questions, answers to questions, incomplete or blocked text, or anything the user can edit. Match the exact public source, part, language and current answer when the button is pressed and again when consent is granted. Never truncate a long explanation to fit the cap.
3. Show a scrollable preview of the exact outgoing text and its language. Explain that the medicine may be identifiable. Present the choice for each new transmission in the interface language. No pre-checked option or permanent consent. If the user cancels or the answer changes, send nothing.
4. If accepted, play the returned audio with the same Stop behavior. Stop on screen exit, language change, Ask or backgrounding. Discard delayed responses for stale screens. A request already sent may still count toward usage. Keep text visible on any error and offer offline options when available.

| Interface | Proposed consent text | Actions |
|---|---|---|
| English | Send the text below and its language to Aushadhi’s server and ElevenLabs to create audio? The text may identify a medicine. ElevenLabs may retain the text and audio. | Send and listen / Cancel |
| ಕನ್ನಡ | ಧ್ವನಿ ರಚಿಸಲು ಕೆಳಗಿನ ಪಠ್ಯ ಮತ್ತು ಅದರ ಭಾಷೆಯನ್ನು Aushadhi ಸರ್ವರ್ ಮತ್ತು ElevenLabs ಗೆ ಕಳುಹಿಸಬೇಕೇ? ಪಠ್ಯದಿಂದ ಔಷಧಿಯ ಹೆಸರು ತಿಳಿಯಬಹುದು. ElevenLabs ಪಠ್ಯ ಮತ್ತು ಧ್ವನಿಯನ್ನು ಉಳಿಸಿಕೊಳ್ಳಬಹುದು. | ಕಳುಹಿಸಿ ಕೇಳಿ / ರದ್ದುಮಾಡಿ |
| हिन्दी | आवाज़ बनाने के लिए नीचे का पाठ और उसकी भाषा Aushadhi के सर्वर और ElevenLabs को भेजें? पाठ से दवा की पहचान हो सकती है। ElevenLabs पाठ और ऑडियो रख सकता है। | भेजें और सुनें / रद्द करें |

Have fluent reviewers check all three prompts and pronunciation before public distribution. [ElevenLabs describes default retention and restricted access to zero retention](https://elevenlabs.io/docs/eleven-api/resources/zero-retention-mode). Avoid promises of immediate deletion by the provider.

## Enforced pilot limits

| Scope | Limit | Behavior |
|---|---|---|
| One new clip | 1,000 Unicode code points | Count the exact UTF-8 decoded text before submission, including punctuation and spaces. Reject longer input and keep the full text on screen. |
| One signed-in pilot user | 3 new clips per day, one request in progress | Public sign-up. Sign-in is needed only for online audio. Use a pseudonymous account ID for counters. |
| All users combined | 5,000 input characters per day | Reset daily counters at midnight in Asia/Kolkata. Reject a request that would exceed the remaining balance before calling the provider. |
| Live provider key | 10,000 credits per monthly quota period | Create a separate TTS-only key in the provider dashboard. Confirm its actual units, reset date and enforced limit before turning on live audio. Do not substitute a character count for this credit ceiling. |

Reserve both daily allowances in one durable transaction before calling ElevenLabs. Fail closed if the counter store is unavailable. Deduplicate retries with a random request ID scoped to the user. Never retry paid calls automatically. Count unclear timeouts conservatively. Reconcile against the provider’s usage report. Alert the operator at 80% of each shared limit. At the cap, only live narration is paused. The existing text and offline recordings remain available. Include a server-side disable switch independent of the APK.

Use the [ElevenLabs key permissions and quota controls](https://elevenlabs.io/docs/overview/administration/workspaces/api-keys). Keep the live key in the hosting service’s secret store. The development key stays on the laptop. Neither key ships to clients.

## Backend and rollout

- Keep the offline APK separate. An online edition needs Android internet permission, a distinct description and revised privacy text in all languages. Audit bundled SDKs for network calls before publishing it. Keep the offline edition available to users who decline networking.
- The online app sends an authenticated HTTPS POST only after consent. Send only the approved answer ID, language, consent version and random request ID. The server retrieves the exact public explanation from its own catalog. The consent preview identifies the text that will be synthesized and explains that the server receives its ID. Map supported languages to fixed voices server-side. Do not forward credentials, device identifiers, whole source passages or history to ElevenLabs. Return an audio stream with caching disabled at the edge.
- The server must check authentication, field types, content length, public passage membership and current consent version. A public passage ID alone cannot establish where arbitrary client text came from. For the initial pilot, include a signed list of approved public answer IDs and text hashes in the app. Match the displayed text locally before showing the online action. The server accepts only IDs from its approved catalog and generates speech on demand. Unknown answers stay local until the text is approved. This limits coverage but prevents the public endpoint from accepting arbitrary personal material. Do not upload unknown answers to populate the registry.
- Keep playback in memory for the session. Avoid shared caches for user-generated audio. Disable request-body logging, trace payloads, storage of raw text and audio, and analytics containing medicine IDs. Keep minimal pseudonymous daily counters and request IDs for at most 48 hours, then retain only aggregate totals. Review the hosting provider’s access logs and privacy terms before activation.
- Test first with a mock speech provider. Verify zero calls on cancellation, no consent, unsupported languages, private labels, questions, unknown answer hashes, expired login, offline mode and quota failures. Race two requests for the final allowance. Confirm a replay in the same session uses no new credits. Test Hindi, Kannada and English, UI language changes during consent, and a provider timeout.
- Launch only after the key cap, quota store, monitoring, privacy copy, reviewer sign-off and emergency disable switch are verified. Public pilot access does not imply permission to send private medical content.
