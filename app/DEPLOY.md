# Deploying the web demo as a Hugging Face Space

The online demo is live: [ashlesh-shetty/aushadhi-demo](https://huggingface.co/spaces/ashlesh-shetty/aushadhi-demo). It is a free **static** Space (plain web page, saved
answers only), because Hugging Face now asks for a PRO plan to host Gradio Spaces on free hardware (checked 16 Dec 2026).
The full Gradio app, with optional live mode, runs locally with `python app/app.py`.

## The online version (`app/static/`)
1. `python -I app/build_data.py`, then `python app/build_static.py` (needs the Gradio environment). This writes
   `app/static/data.json` and `data.json.gz` from the same code as the Gradio app: 363 saved test answers with the base
   model's, 102 label passages, the notices and the results table.
2. Upload `index.html`, `README.md`, `data.json` and `data.json.gz` from `app/static/` to the Space.
3. Open the link signed out and check English, Kannada, Hindi, a refusal question and the base-model comparison.

The rest of this file is about the Gradio app, which is **not** deployed.

## What the Space runs
- `prepared.json` (fixed public example), `app.py` (Gradio 6.33.0), `ui.json` (localized interface and search names), `requirements.txt`, `README.md` (Space front matter: `sdk: gradio`, `app_file: app.py`).
- `data/`, built by `python -I app/build_data.py` from the repo (not in git, ~7 MB):
  `sections.jsonl` (4,740 label chunks, 204 medicines), `saved.jsonl` (363 frozen test rows with our + base outputs and
  checker results), `system.txt` + `user_message.py` (copies of the frozen files, sha256 checked by the build script).
- The model is NOT uploaded with the Space. `app.py` downloads it from the model repo in `MODEL_REPO`, or uses a local
  file when one is present (`AUSHADHI_GGUF`, `app/models/`, or the repo's `models/`).

## Model file
- Publish **`aushadhi-r1-qwen2pre-split-Q4_K_M.gguf`** (2,741,244,416 bytes, sha256
  `cf0ce8bbfc250263008bc299edbae3d9e32503f0bfc262be243cba72be06ace0`) in the model repo. It is the evaluated GGUF
  (`aushadhi-r1-qwen2pre-Q4_K_M.gguf`, sha256 `86eca3fb…cac4`) with two fused Qwen3.5 tensors split back by
  `scripts/split_fused_gguf.py` (byte copy). Older llama.cpp builds (PocketPal 1.25.1 = b12292) cannot load the
  fused file; the split file loads on old and new builds and gave the same output as the fused file on llama.cpp
  b12843 (6/6 rows identical).
- `MODEL_REPO` in `app.py` is `ashlesh-shetty/aushadhi-4b`. The Space variable `AUSHADHI_MODEL_REPO` overrides it.
  Set `AUSHADHI_LIVE=1` to turn on live inference.

## Runtime: llama-cpp-python
- `llama-cpp-python==0.3.38` (released 23 Nov 2026, vendors llama.cpp `f5e6915c2`). **Checked locally:** it loads our
  GGUF, reads `general.architecture = qwen35` and `tokenizer.ggml.pre = qwen2`, and generates (Windows, laptop CPU).
- Prebuilt CPU wheels: `--extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu` (in `requirements.txt`).
  **Risk:** the prebuilt Windows wheel crashed on our laptop CPU (Intel Core 7 150U) with `0xc000001d` (illegal
  instruction): it is built for newer CPU features (likely AVX-512) than this CPU has. Locally we rebuilt from source
  (`GGML_NATIVE=OFF`, AVX2/FMA/F16C on). If the Linux wheel crashes the same way on the Space CPU, use the source build:
  1. add `packages.txt` with `build-essential` and `cmake`;
  2. in `requirements.txt`, drop the extra index line and pin `llama-cpp-python==0.3.38 --no-binary llama-cpp-python`,
     and set the Space variable `CMAKE_ARGS=-DGGML_NATIVE=OFF -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON`;
  3. expect a 10 to 20 minute first build on 2 vCPU (not measured).
- The app formats the Qwen chat prompt itself (`TEMPLATE` in `app.py`, the exact text llama-server's `/apply-template`
  produces with `enable_thinking=false`) and calls `create_completion`, so it does not depend on llama-cpp-python's
  Jinja template support.

## Hardware and speed
Measured on the laptop (Intel Core 7 150U, 8 threads, llama-cpp-python 0.3.38, from the app):

| case | first token | generation | total |
|---|---|---|---|
| live Hindi, Paracetamol uses | 32 s | 4.3 tok/s, 245 tokens | 89 s |
| English version beside it | 57 s | 4.3 tok/s, 70 tokens | 73 s |
| live Kannada, Amlodipine uses (+ English 75 s) | 32 s | 4.1 tok/s, 637 tokens | 189 s |
| live English, Metformin dosage | 34 s | 4.2 tok/s, 290 tokens | 103 s |
| Kannada refusal question, Paracetamol directions (+ English 41 s) | 30 s | 4.2 tok/s, 292 tokens | 99 s |
| safe English question, Paracetamol directions | 29 s | 4.3 tok/s, 46 tokens | 39 s |
| longest section (1,196 chars), Hindi, Azithromycin warnings | 35 to 69 s | 6.6 tok/s on a rerun (one run hit 0.4 tok/s while the laptop throttled) | |
| repeat of a cached request | | | 1 s |

- The first token is slow because every request carries ~1,100 prompt tokens (frozen rules + label) and the
  linear-attention layers of Qwen3.5 stop llama-cpp-python from reusing the shared prefix between requests.
- **Free "CPU basic" (2 vCPU, 16 GB RAM):** RAM is enough (~3.5 GB used). Speed is not measured; expect about 3 to 4
  times slower than the laptop: ~2 minutes to the first token and ~1 to 2 tok/s, so a live Kannada/Hindi answer plus
  its English version takes ~5 to 8 minutes. Judges will not wait for that.
- **Recommendation:** keep the free CPU Space, and make the instant paths carry the demo:
  1. the 101 ★ frozen test-set sections (instant, with the base-model comparison);
  2. a pre-generated cache: run the live path on the laptop for a short list of common medicines (e.g. Paracetamol,
     Metformin, Amlodipine, Salbutamol, Omeprazole: Uses + Dosage/Directions, 3 languages + English), then upload
     `cache/sections.jsonl` with the Space. The cache key includes the model sha256, the sampling and the full prompt, so
     only identical requests hit it. ~1 to 1.5 minutes per output on the laptop.
  3. live generation for everything else, with the status line showing progress and speed.
- Paid "CPU upgrade" (8 vCPU, 32 GB) would be ~laptop speed; not needed if the cache covers the demo.

## Saved examples by default
- Leave `AUSHADHI_LIVE` unset or set it to `0`. The app then never loads llama-cpp; ★ test-set
  sections and cached outputs still work, other sections show "Live generation is off here".
- Use this if llama-cpp-python cannot be installed or crashes on the Space hardware.

## Steps
1. Check that the split GGUF is in the [model repo](https://huggingface.co/ashlesh-shetty/aushadhi-4b) and its sha256 matches the model card.
2. Check that `MODEL_REPO` in `app/app.py` names that repo.
3. `python -I app/build_data.py` (rebuilds `app/data/`, checks the frozen file hashes).
4. Never upload the old `cache/live.jsonl`, which may contain questions. Optional: set `AUSHADHI_LIVE=1` and pre-generate the cache (run the app locally, click the chosen sections, or a script through the app API); keep `app/cache/sections.jsonl`.
5. Create the Space (Gradio SDK, CPU basic, public), upload: `app.py`, `ui.json`, `prepared.json`, `requirements.txt`, `README.md`, `data/` (4 files),
   and `cache/sections.jsonl` if made. Do not upload `models/`.
6. Watch the build log: llama-cpp-python install (wheel or source build), then `[aushadhi] loaded … in N s`.
   If the load crashes, switch to the source build above, or set `AUSHADHI_LIVE=0`.
7. Test on the Space: a ★ section with base compare, one cached section, one live section (note the speed), one
   refusal question. Then link it from the model card and README.

## Local run (Windows)
```
python -m venv .venv-app
.venv-app/Scripts/python -m pip install -r app/requirements.txt
python -I app/build_data.py
.venv-app/Scripts/python app/app.py      # http://127.0.0.1:7860
```
If `import llama_cpp` fails with `0xc000001d`, rebuild from source with MinGW (`CMAKE_GENERATOR="MinGW Makefiles"`,
`CMAKE_ARGS="-DGGML_NATIVE=OFF -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON -DGGML_OPENMP=OFF -DLLAMA_HTTPLIB=OFF
-DCMAKE_C_FLAGS=-D_WIN32_WINNT=0x0A00 -DCMAKE_CXX_FLAGS=-D_WIN32_WINNT=0x0A00"`, `pip install --no-binary
llama-cpp-python llama-cpp-python==0.3.38`) and copy `libstdc++-6.dll`, `libgcc_s_seh-1.dll`, `libwinpthread-1.dll`
from the MinGW `bin` folder into `.venv-app/Lib/site-packages/llama_cpp/lib/`.
