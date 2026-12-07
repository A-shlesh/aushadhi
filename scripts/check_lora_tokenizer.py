"""Which tokenization did the adapter learn? + PEFT cross-check of scripts/merge_lora.py. Run with .venv-hf5:

  .venv-hf5/Scripts/python -I scripts/check_lora_tokenizer.py --base models/qwen3.5-4b-hf \
      --adapter <adapter dir> --train-csv <AutoScientist train csv> [--merged models/merged-test] [--n 2]

Why: AutoScientist re-saved the tokenizer with a different pre-tokenizer regex (\\p{L}+ instead of
[\\p{L}\\p{M}]+), which splits Kannada/Hindi at every vowel sign. If training used it, llama.cpp (which uses
the real Qwen3.5 regex) feeds the model token sequences it never saw.

How: load the base in bf16 + the adapter with PEFT. For n training rows per language, build the exact
training text (user = prompt column, assistant = completion, Qwen chat template, thinking off) and score
the completion tokens (teacher forcing) under both tokenizers, adapter off (= base) and on (= trained).
Reports nats per completion byte (comparable across tokenizations). The tokenizer the adapter learned is
the one where 'on' improves most over 'off'. Then merge_and_unload() and compare every LoRA-target weight
with the --merged dir (max abs diff in bf16 steps).
"""
import argparse
import csv
import json
import os
import re
import time

import torch
from peft import PeftModel
from safetensors import safe_open
from tokenizers import Tokenizer
from transformers import AutoModelForImageTextToText

LANG_RE = re.compile(r"^Language: (\w+)", re.M)
LANGS = {"kn", "hi"}  # English is tokenized the same by both tokenizers
CODE = {"English": "en", "Kannada": "kn", "Hindi": "hi"}


def load_rows(path, n):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    by = {}
    seen = set()
    for r in rows:
        m = LANG_RE.search(r["prompt"])
        key = (r["prompt"], r["completion"])
        if not m or key in seen or re.search(r"^Question:", r["prompt"], re.M):
            continue
        seen.add(key)
        by.setdefault(CODE[m.group(1)], []).append(r)
    return {lang: v[:n] for lang, v in by.items() if lang in LANGS}


def encode(tok, prompt, completion):
    # exact Qwen3.5 template output for [user, assistant] (assistant after the last user -> empty think block)
    head = f"<|im_start|>user\n{prompt.strip()}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    h = tok.encode(head, add_special_tokens=False).ids
    c = tok.encode(completion.strip() + "<|im_end|>", add_special_tokens=False).ids
    return h, c


@torch.no_grad()
def nll(model, h, c):
    ids = torch.tensor([h + c])
    logits = model(input_ids=ids).logits[0, len(h) - 1:-1].float()
    return torch.nn.functional.cross_entropy(logits, torch.tensor(c), reduction="sum").item()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--train-csv", required=True)
    ap.add_argument("--merged")
    ap.add_argument("--n", type=int, default=2)
    ap.add_argument("--out", default="notes/phase6a/tokenizer_check.json")
    a = ap.parse_args()
    torch.set_num_threads(os.cpu_count() or 8)

    toks = {"train_tok": Tokenizer.from_file(os.path.join(a.adapter, "tokenizer.json")),
            "qwen_tok": Tokenizer.from_file(os.path.join(a.base, "tokenizer.json"))}
    rows = load_rows(a.train_csv, a.n)
    t0 = time.time()
    model = AutoModelForImageTextToText.from_pretrained(a.base, dtype=torch.bfloat16, low_cpu_mem_usage=True)
    model = PeftModel.from_pretrained(model, a.adapter)
    model.eval()
    print(f"loaded in {time.time() - t0:.0f}s", flush=True)

    res = []
    for lang, rs in rows.items():
        for i, r in enumerate(rs):
            nbytes = len((r["completion"].strip() + "<|im_end|>").encode("utf-8"))
            for tname, tok in toks.items():
                h, c = encode(tok, r["prompt"], r["completion"])
                ts = time.time()
                rec = {"lang": lang, "row": i, "tokenizer": tname, "n_completion_tokens": len(c), "bytes": nbytes}
                with model.disable_adapter():
                    rec["base_nats_per_byte"] = nll(model, h, c) / nbytes
                rec["trained_nats_per_byte"] = nll(model, h, c) / nbytes
                rec["seconds"] = round(time.time() - ts)
                res.append(rec)
                print(json.dumps(rec), flush=True)

    summary = {}
    for lang in rows:
        for tname in toks:
            xs = [x for x in res if x["lang"] == lang and x["tokenizer"] == tname]
            b = sum(x["base_nats_per_byte"] for x in xs) / len(xs)
            t = sum(x["trained_nats_per_byte"] for x in xs) / len(xs)
            summary[f"{lang}/{tname}"] = {"base": round(b, 4), "trained": round(t, 4), "gain": round(b - t, 4),
                                          "tokens": sum(x["n_completion_tokens"] for x in xs)}
    print(json.dumps(summary, indent=1), flush=True)

    cross = None
    if a.merged:
        merged = model.merge_and_unload()
        sd = merged.state_dict()
        idx = json.load(open(os.path.join(a.merged, "model.safetensors.index.json")))["weight_map"]
        ak = []
        with safe_open(os.path.join(a.adapter, "adapter_model.safetensors"), "pt") as f:
            ak = sorted({re.sub(r"\.lora_[AB]\.weight$", ".weight", k.replace("base_model.model.", "", 1))
                         for k in f.keys()})
        worst, n_exact = 0.0, 0
        for k in ak:
            with safe_open(os.path.join(a.merged, idx[k]), "pt") as f:
                mine = f.get_tensor(k).float()
            peft_w = sd[k].float()
            d = (mine - peft_w).abs()
            step = peft_w.abs().clamp_min(1e-6) * 2 ** -7  # one bf16 step (8-bit mantissa)
            worst = max(worst, (d / step).max().item())
            n_exact += int(torch.equal(mine, peft_w))
        cross = {"tensors": len(ak), "identical": n_exact, "worst_diff_in_bf16_steps": round(worst, 2)}
        print("PEFT merge_and_unload vs merge_lora.py:", cross, flush=True)

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump({"rows": res, "summary": summary, "peft_crosscheck": cross,
               "seconds": round(time.time() - t0)}, open(a.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
