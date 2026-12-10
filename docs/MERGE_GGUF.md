# LoRA adapter → merged model → Q4_K_M GGUF (runbook)

AutoScientist gives a PEFT LoRA adapter. The phone needs one 4-bit GGUF file. These steps turn the adapter
into `models/<name>-Q4_K_M.gguf` on a Windows laptop with no GPU. They were tested end to end on 7 Dec 2026
with the AutoScientist test adapter (Phase 6a dry run). Timings below are from that run (Windows 11, CPU, 15.7 GB RAM).

## One-time setup (already done on this laptop)

| What | Where | Notes |
|---|---|---|
| Base weights `Qwen/Qwen3.5-4B` @ `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` | `models/qwen3.5-4b-hf/` | 2 shards, 9.32 GB. sha256 `26a93f06…` (00001) and `cb544bd9…` (00002), the same as the HF LFS ids. |
| llama.cpp source at tag `b12843` (the same tag as `tools/llama.cpp`) | `tools/llama.cpp-b12843/` | from `https://github.com/ggml-org/llama.cpp/archive/refs/tags/b12843.zip` (40.5 MB). It has `convert_hf_to_gguf.py`, `convert_lora_to_gguf.py`, `conversion/`, `gguf-py/` (gguf 0.19.0, used from the folder). |
| `.venv-merge/` (merge + convert) | repo root | torch 2.11.0+cpu, transformers 4.57.6 (the converter's pin), numpy 2.2.6, safetensors 0.8.0, sentencepiece 0.2.3, protobuf 4.25.9 |
| `.venv-hf5/` (checks only, optional) | repo root | torch 2.11.0+cpu, transformers 5.26.0, peft 0.22.0, accelerate 1.16.0 |

Download commands (if needed again):
```bash
R=https://huggingface.co/Qwen/Qwen3.5-4B/resolve/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
cd models/qwen3.5-4b-hf
for f in config.json chat_template.jinja tokenizer_config.json tokenizer.json vocab.json merges.txt \
  model.safetensors.index.json preprocessor_config.json video_preprocessor_config.json LICENSE \
  model.safetensors-00001-of-00002.safetensors model.safetensors-00002-of-00002.safetensors; do
  curl -fL --retry 10 -C - -o $f $R/$f; done
sha256sum model.safetensors-0000*   # must match the HF LFS sha256; on a dropped connection, rerun (it resumes)
```
`curl` once exited with code 0 on a short file (3.81 of 3.99 GB). Always check the sha256.

```bash
python -m venv .venv-merge
.venv-merge/Scripts/python -m pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cpu
.venv-merge/Scripts/python -m pip install transformers==4.57.6 "numpy~=2.2.6" "sentencepiece>=0.1.98,<0.3.0" "protobuf>=4.21.0,<5.0.0" safetensors
```

## Phase 5 run (adapter → GGUF in about 10 min, after the adapter download)

1. Download the adapter from AutoScientist into e.g. `notes/autoscientist_run1/weights/`. Check that
   `adapter_config.json` says `"peft_type": "LORA"`, has no DoRA and no `modules_to_save`, and has
   `base_model_name_or_path` = `togethercomputer/Qwen3.5-4B`.
2. Merge (2.5 min, peak RAM 8.3 GB, writes 9.3 GB):
   ```bash
   .venv-merge/Scripts/python -I scripts/merge_lora.py --adapter notes/autoscientist_run1/weights \
       --base models/qwen3.5-4b-hf --out models/merged-run1
   ```
   It prints `verified 128 merged tensors, worst relative error ~4e-03 (bf16 rounding)` and writes `merge_info.json`.
3. Convert + quantize (5 min: f16 2.5 min, Q4_K_M 2.3 min):
   ```bash
   .venv-merge/Scripts/python -I scripts/make_gguf.py --merged models/merged-run1 --name aushadhi-4b
   ```
   → `models/aushadhi-4b-Q4_K_M.gguf` (+ `.sha256`, `aushadhi-4b.gguf_info.json`). Add `--keep-f16` to keep the 8.4 GB f16.
4. Eval config: copy `configs/qwen3.5-4b.json`, change only `model_name`/`model_path`. Run generate.py with
   **`--placement user`** (see the format section below):
   ```bash
   python -I scripts/generate.py --config configs/aushadhi-4b.json --system prompts/system.txt --placement user \
       --name trained_run1 --rows eval/test_rows.jsonl
   ```
5. Optional: delete `models/merged-run1/` (9.3 GB) after the GGUF is checked.

Total from adapter download to GGUF ready: **~10 min** (plus the adapter download, ~170 MB).
The eval itself is ~4 h. For a quicker look first, use Plan B below.

## What the scripts do and why

- **`scripts/merge_lora.py`**: for each LoRA pair, `W = bf16(fp32(W) + alpha/r · B·A)` (scale 64/32 = 2.0), shard by shard.
  It does the same math as PEFT `merge_and_unload()`. It works directly on tensors because transformers 4.57.6
  (the converter's pin) has no `qwen3_5` model class, and so that RAM stays at about one shard.
  Adapter keys `base_model.model.model.language_model.layers.N...` map 1:1 to the base keys
  `model.language_model.layers.N...`, so the multimodal prefix needs no fix. The vision tower and MTP weights are copied unchanged.
  Tokenizer, chat template and configs come from the **base** (see the tokenizer note below).
  Every merged tensor is re-read and checked.
- **`scripts/make_gguf.py`**: runs `convert_hf_to_gguf.py <merged> --outtype f16 --no-mtp`, then `llama-quantize … Q4_K_M`.
  The text model only: vision tensors are dropped by the converter. `--no-mtp` drops the multi-token-prediction head
  (bartowski's base GGUF keeps it, as block 33). That makes the file 2.74 GB instead of 3.01 GB, and older phone builds of llama.cpp load it.
  Expected harmless warnings: `Failed to load model config … qwen3_5 … Trying to load config.json instead`
  (transformers 4.57.6 doesn't know qwen3_5; the converter reads config.json directly) and `Unknown RoPE type: default`
  (the RoPE metadata matches the base GGUF: freq_base 1e7, sections [11,11,10,0], dims 64).
- **`scripts/check_lora_tokenizer.py`** (`.venv-hf5`, optional, ~15 min per row and tokenizer on CPU): scores training rows with the adapter off/on
  under both tokenizers, then cross-checks merge_lora.py against PEFT `merge_and_unload()`.

## Test GGUF (Phase 6a dry run)

| file | bytes | sha256 |
|---|---|---|
| `models/aushadhi-test-f16.gguf` | 8,424,390,464 | `8c1b1391f5f68e7e0512d0a1e16dfa75660f38917962ee1f6e9a54748f792607` |
| `models/aushadhi-test-Q4_K_M.gguf` | 2,741,241,664 | `f6725deafcbdd47d4b6f1b3a85d76615e1609ea6df113ac4bff586307daf3821` |
| `models/lora/aushadhi-test-lora-f16.gguf` (Plan B) | 84,952,608 | — |

GGUF metadata vs `bartowski/Qwen_Qwen3.5-4B-Q4_K_M.gguf`: same arch `qwen35`, pre-tokenizer `qwen35`, EOS 248046,
pad 248044, the same chat template (7,756 chars), the same RoPE. Differences: 32 blocks instead of 33 (no MTP), and **no imatrix**
(bartowski quantized with an importance matrix, we didn't). An NFC normalizer flag is added (newer converter; HF does NFC too).

## Inference format (must match training)

AutoScientist has no system field. The uploaded `prompt` column was `system.txt + "\n\n" + user message`.
The adapter folder ships Qwen3.5's own chat template (the same as the base except one missing error check), so the trained
sequence is:

```
<|im_start|>user
{prompts/system.txt, stripped}

{user message from scripts/user_message.py}<|im_end|>
<|im_start|>assistant
<think>

</think>

{completion}<|im_end|>
```

At inference: llama-server `--jinja`, `chat_template_kwargs {"enable_thinking": false}`, messages =
`[{"role": "user", "content": system + "\n\n" + prompt}]` (no system message). The template then ends the prompt
with `<|im_start|>assistant\n<think>\n\n</think>\n\n`, exactly as in training. `generate.py --placement user` does this.
The baseline (untrained) keeps `--placement system`, as frozen in Phase 3.

### Tokenizer note (Kannada/Hindi)

**AutoScientist trained Kannada/Hindi with a different tokenization than llama.cpp uses.** The `tokenizer.json`
saved with the adapter (re-saved by transformers 5.13) has the Qwen2 pre-tokenizer regex `\p{L}+`. The real
Qwen3.5 regex is `[\p{L}\p{M}]+`. With the old regex, every vowel sign / virama / nukta (`\p{M}`) breaks a word apart.
The vocab, merges and special tokens are identical; only the splitting differs. English is unaffected (80/80 gold texts give the same ids).
On the 120 gold completions it gives Kannada +22% tokens and Hindi +48% tokens, and 40/40 completions per language get different ids.

Evidence that training really used the old split (`scripts/check_lora_tokenizer.py`, one Kannada training row, nats per byte, lower = better):

| tokenizer | base (adapter off) | trained (adapter on) |
|---|---|---|
| adapter's (old regex) | 0.505 | **0.152** (-0.353) |
| real Qwen3.5 | 0.140 | 0.158 (+0.018, slightly worse) |

The adapter learned the old split. Under the real split it gives no gain on Kannada. Only 1 row was scored: Python CPU scoring
takes ~15 min per pass on this laptop. The Hindi rows were not scored.

llama.cpp has the old regex as pre-tokenizer `qwen2`. Set it in the GGUF (48 s, no re-quantizing):
```bash
.venv-merge/Scripts/python -E -s tools/llama.cpp-b12843/gguf-py/gguf/scripts/gguf_new_metadata.py \
    models/<name>-Q4_K_M.gguf models/<name>-qwen2pre-Q4_K_M.gguf --pre-tokenizer qwen2 --force
```
Checked with `llama-server /tokenize`: the `qwen2pre` GGUF gives ids identical to the adapter's tokenizer on all 240 gold
prompts + completions in all 3 languages. The normal GGUF gives ids identical to the real Qwen tokenizer. PocketPal reads the same metadata,
so the phone would follow the GGUF.

But with the test adapter, the `qwen2pre` GGUF looped on one Hindi row (a nukta `़` repeated until 1024 tokens).
Frozen checkers on the 6 kn/hi smoke rows: 2/6 (qwen2pre) vs 3/6 (normal). The test adapter is too weak to decide.
**Phase 5:** run the real trained GGUF both ways on ~30 kn/hi seed rows, pick the better one, and use it for the
frozen eval and the phone. Write down the choice. Max tokens 1024 still fit: the longest gold completion is 769 (kn) / 585 (hi) tokens
under the old split. Also worth asking Adaption whether their trainer can keep the base tokenizer as it is.

### Decision (Phase 5, round 1 model, 9 Dec 2026): normal pre-tokenizer (`qwen35`)

Both GGUFs of the round 1 model (`aushadhi-r1-Q4_K_M.gguf` sha256 `e3f7f48e…`, and the `qwen2pre` copy `86eca3fb…`)
were run with `generate.py --placement user` on the 124 Kannada/Hindi **dev** seed rows (62 clean seed chunks that are
not gold and not in train/val; framycetin skipped). Dev rows only, never `eval/test_rows.jsonl`. Frozen checkers via
`scripts/run_dev_eval.py --part seed`:

| explain rows (dev seed) | base (bartowski, system) | normal (`qwen35`) | `qwen2pre` |
|---|---|---|---|
| Kannada overall pass | 46.8% (29/62) | **91.9% (57/62)** | 90.3% (56/62) |
| Hindi overall pass | 17.7% (11/62) | **83.9% (52/62)** | **83.9% (52/62)** |
| All overall pass | 32.3% (40/124) | **87.9% (109/124)** | 87.1% (108/124) |
| Facts | 78.2% | **92.7%** | 89.5% |
| Serious-warning coverage | 50.0% | 92.9% | **96.4%** |
| No advice + exact closing | 64.5% | 99.2% | 99.2% |
| Script + digits | 83.9% | 96.8% | **98.4%** |
| Form | 87.9% | 100% | 100% |
| Loops / hit max_tokens | 3 | **0** | **0** |
| Median generated tokens kn / hi | – | 382 / 325 | 368 / 328 |
| Generation tok/s (median) | 8.17 | **8.66** | 8.44 |

Row by row: both pass 101, only normal 8, only `qwen2pre` 7. The two are a tie within noise; the 6a worry (adapter only
helps under the old split) did not show up with this much stronger adapter. **Choice: the normal GGUF** (one more pass,
better facts, no metadata change, so any llama.cpp / PocketPal build reads it the standard way, slightly faster). It is
used for the dev eval, the frozen test eval and the phone. The `qwen2pre` file is kept only as a record.

### Decision changed (10 Dec 2026): `qwen2pre` GGUF

The seed rows above are explain rows only. The dev **refusal** rows later showed a problem the seed rows could not:
with the normal GGUF the model misspells "label" in the fixed Kannada refusal sentence (`ಲೇಬ್ಲ್` instead of `ಲೇಬಲ್`,
sometimes `ಲ್ಳ` for `ಲ್ಲ`), so the exact opener check fails. The training data spells it right all 589 times, so the
cause is the pre-tokenizer split, not the data. The same Kannada slip showed on the frozen test run of the normal GGUF
(`aushadhi_4b`, Kannada refusal 0/15, all for this reason; reported as is in `eval/RESULTS.md`).

Dev check, 36 dev refusal/answer rows (`--part val`), same adapter, only the pre-tokenizer differs:

| dev refusal/answer rows | normal (`qwen35`) | `qwen2pre` |
|---|---|---|
| Refusal correct, all | 51.9% | **88.9%** |
| Kannada / Hindi / English refusal | 10.0 / 62.5 / 88.9 | **90.0 / 87.5 / 88.9** |
| Answer correct | 100% | 100% |
| `ಲೇಬಲ್` right / `ಲೇಬ್ಲ್` wrong | 2 / 16 | **20 / 0** |

With explain rows a tie (87.1% vs 87.9%) and refusals far better, **the choice is now `qwen2pre`**
(`models/aushadhi-r1-qwen2pre-Q4_K_M.gguf`, sha256 `86eca3fb…`), which matches how AutoScientist tokenized the
training data. It is the second frozen test candidate (`aushadhi_4b_qwen2pre`) and the phone model. On the phone the
file must keep its `tokenizer.ggml.pre = qwen2` metadata (no re-conversion).

## Plan B: base GGUF + LoRA GGUF (quick laptop evals, not for the phone)

```bash
.venv-merge/Scripts/python -E -s tools/llama.cpp-b12843/convert_lora_to_gguf.py --base models/qwen3.5-4b-hf \
    --outtype f16 --outfile models/lora/<name>-lora-f16.gguf <adapter dir>          # 15 s, 85 MB
```
Config: a copy of `configs/qwen3.5-4b.json` with `"server_args": ["--jinja", "--lora", "models/lora/<name>-lora-f16.gguf"]`.
Tested: it loads (warnings `cannot use buft 'CPU_REPACK', fallback to CPU` are harmless) at 8.7 tok/s.
The outputs are **not identical** to the merged Q4_K_M: the LoRA is applied on top of the already-quantized base, while the merged model is
quantized after merging. So Plan B is good for a quick check, but the reported numbers must come from the merged GGUF.
Note: `convert_lora_to_gguf.py` reads the base shard headers, so the base safetensors must be present.

## Smoke test (Phase 6a, test adapter, 10 seed rows not used in training)

Settings: the frozen `configs/qwen3.5-4b.json` with only the model path changed. llama.cpp b12843, 8 threads, ctx 4096.

| run | rows | gen tok/s (median) | s/row | exact closing | thinking text | truncated | frozen checkers |
|---|---|---|---|---|---|---|---|
| merged Q4_K_M, `--placement user` | 10 (4 en, 3 kn, 3 hi) | 9.1 | ~40 | 10/10 | 0 | 0 | 6/10 |
| merged Q4_K_M, `--placement system` | 2 (en, kn) | 9.3 | ~31 | 2/2 | 0 | 0 | 2/2 |
| Plan B base + LoRA, `--placement user` | 2 (en, kn) | 8.7 | ~32 | 2/2 | 0 | 0 | 1/2 |

(Base Qwen3.5-4B bartowski Q4_K_M in Phase 0: 7.6 tok/s. Ours is a bit faster, with no MTP block and no imatrix.)
All outputs were in the asked language/script. The test adapter's checker fails (time units, a dropped 500 mg, a Latin name,
long sentences) don't matter: it was trained on 192 gold rows + 1,100 augmented rows. System role vs in-user
on the same 2 rows: the English output was identical token for token. The Kannada output differed (the system-role one was longer and added a
name sentence). Two rows say nothing about quality, so Phase 5 uses the training format (`--placement user`).
