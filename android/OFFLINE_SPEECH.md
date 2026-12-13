# Offline speech

Run `python scripts/setup_speech.py` from the repository root with Python 3.11+ before the first Android build. Only missing or invalid files need the network. The script pins downloads and verifies SHA-256. The APK includes the Kannada models and the ARM64 runtime. The language model for general questions still uses the existing setup flow.

English and Hindi use Android on-device recognition and installed offline voices. Language availability varies by device. Kannada uses bundled models for both steps. Speak starts one utterance after permission. Review the transcript and tap Ask. Read aloud can be switched off before sending. No microphone activation on screen entry, continuous listening, saved recordings or cloud speech calls.

## Attribution

* [Swanada](https://huggingface.co/gnumanth/swanada) by Hemanth HM, Kannada Studio INT8 CTC, preprocessor and vocabulary, MIT.
* [Ninada](https://huggingface.co/gnumanth/ninada) by Hemanth HM, Kannada Mobile model and vocabulary, unmodified, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credits to [AI4Bharat Rasa](https://huggingface.co/datasets/ai4bharat/Rasa) and [IISc SPIRE Lab SYSPIN](https://syspin.org/) for voice data and initialization. Runtime code under MIT.
* [ONNX Runtime Android 1.23.2](https://github.com/microsoft/onnxruntime/tree/v1.23.2) by Microsoft, MIT. License files and third-party notices are in the APK under assets/speech.

Speech recognition and pronunciation can be wrong. Check the written label and transcript, especially names and amounts. Prepared answers come only from the matching public passage and have no clinical review.
