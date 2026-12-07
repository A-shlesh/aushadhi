"""Merge a PEFT LoRA adapter (AutoScientist output) into the Qwen/Qwen3.5-4B safetensors, shard by shard.

  .venv-merge/Scripts/python -I scripts/merge_lora.py --adapter <adapter dir> \
      --base models/qwen3.5-4b-hf --out models/merged-test

For every LoRA pair:  W_merged = bf16( fp32(W) + scale * (fp32(B) @ fp32(A)) ),  scale = alpha / r
(alpha / sqrt(r) with rslora). This is what PEFT's merge_and_unload() computes, done directly on the
tensors: no model class is needed (transformers 4.57.6, which the llama.cpp converter pins, has no
qwen3_5 model), RAM stays at about one shard, and the vision tower / MTP tensors are copied unchanged.
The sum is rounded to bf16 once (PEFT on a bf16 model rounds the delta, then the sum: at most 1 bf16 step apart).

Checks: every adapter pair must match a base tensor with the right shape; DoRA, bias, fan_in_fan_out,
modules_to_save and embedding/lm_head LoRA are refused. Every merged tensor is re-read and compared with
the expected value. Tokenizer + chat template + configs are copied from the base (not the adapter's re-saved
tokenizer, whose pre-tokenizer regex differs, see docs/MERGE_GGUF.md). Writes <out>/merge_info.json.
"""
import argparse
import ctypes
import hashlib
import json
import os
import re
import shutil
import sys
import time

import torch
from safetensors import safe_open
from safetensors.torch import save_file

COPY_FILES = ["config.json", "chat_template.jinja", "tokenizer.json", "tokenizer_config.json", "vocab.json",
              "merges.txt", "preprocessor_config.json", "video_preprocessor_config.json", "LICENSE",
              "model.safetensors.index.json"]


def peak_rss_gb():
    """Peak working set of this process in GB (Windows), else ru_maxrss."""
    if os.name == "nt":
        class PMC(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        from ctypes import wintypes
        c = PMC()
        c.cb = ctypes.sizeof(PMC)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        k32.K32GetProcessMemoryInfo.restype = wintypes.BOOL
        if not k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            return None
        return round(c.PeakWorkingSetSize / 1e9, 2)
    import resource
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def load_adapter(adapter_dir):
    cfg = json.load(open(os.path.join(adapter_dir, "adapter_config.json"), encoding="utf-8"))
    assert cfg.get("peft_type") == "LORA", cfg.get("peft_type")
    for key, bad in [("use_dora", True), ("fan_in_fan_out", True)]:
        assert cfg.get(key) is not bad, f"{key}={cfg.get(key)} not supported"
    assert cfg.get("bias", "none") == "none", "LoRA bias not supported"
    assert not cfg.get("modules_to_save"), "modules_to_save not supported"
    assert not cfg.get("rank_pattern") and not cfg.get("alpha_pattern"), "per-module rank/alpha not supported"
    r, alpha = cfg["r"], cfg["lora_alpha"]
    scale = alpha / (r ** 0.5) if cfg.get("use_rslora") else alpha / r
    pairs = {}
    with safe_open(os.path.join(adapter_dir, "adapter_model.safetensors"), "pt") as f:
        for k in f.keys():
            m = re.fullmatch(r"base_model\.model\.(.+)\.lora_([AB])(?:\.default)?\.weight", k)
            assert m, f"unexpected adapter tensor {k}"
            base_key = m.group(1) + ".weight"
            assert "embed_tokens" not in base_key and "lm_head" not in base_key, base_key
            pairs.setdefault(base_key, {})[m.group(2)] = f.get_tensor(k)
    for k, v in pairs.items():
        assert set(v) == {"A", "B"}, f"incomplete pair {k}"
        assert v["A"].shape[0] == r and v["B"].shape[1] == r, (k, v["A"].shape, v["B"].shape)
    return cfg, scale, pairs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True, help="dir with adapter_config.json + adapter_model.safetensors")
    ap.add_argument("--base", required=True, help="Qwen/Qwen3.5-4B HF dir (safetensors shards + index)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()
    torch.set_grad_enabled(False)

    cfg, scale, pairs = load_adapter(a.adapter)
    index = json.load(open(os.path.join(a.base, "model.safetensors.index.json"), encoding="utf-8"))
    weight_map = index["weight_map"]
    missing = [k for k in pairs if k not in weight_map]
    assert not missing, f"adapter targets not in base: {missing[:5]}"
    print(f"adapter: {len(pairs)} LoRA pairs, r={cfg['r']} alpha={cfg['lora_alpha']} scale={scale}", flush=True)

    os.makedirs(a.out, exist_ok=True)
    stats, done = [], set()
    for shard in sorted(set(weight_map.values())):
        ts = time.time()
        out = {}
        with safe_open(os.path.join(a.base, shard), "pt") as f:
            meta = f.metadata() or {}
            for k in f.keys():
                w = f.get_tensor(k)
                if k in pairs:
                    A, B = pairs[k]["A"].float(), pairs[k]["B"].float()
                    assert (B.shape[0], A.shape[1]) == tuple(w.shape), (k, w.shape, B.shape, A.shape)
                    delta = scale * (B @ A)
                    merged = (w.float() + delta).to(w.dtype)
                    stats.append({"tensor": k, "rel_delta": round((delta.norm() / w.float().norm()).item(), 5)})
                    out[k] = merged
                    done.add(k)
                else:
                    out[k] = w
        meta = {**meta, "format": "pt"}
        save_file(out, os.path.join(a.out, shard), metadata=meta)
        del out
        print(f"  {shard}: written in {time.time() - ts:.0f}s, peak RAM {peak_rss_gb()} GB", flush=True)
    assert done == set(pairs), f"not merged: {sorted(set(pairs) - done)[:5]}"

    # verify: re-read every merged tensor and compare with base + delta (tolerance: bf16 rounding)
    worst = 0.0
    for k in sorted(pairs):
        shard = weight_map[k]
        with safe_open(os.path.join(a.base, shard), "pt") as fb, safe_open(os.path.join(a.out, shard), "pt") as fm:
            w, m = fb.get_tensor(k).float(), fm.get_tensor(k).float()
        exp = w + scale * (pairs[k]["B"].float() @ pairs[k]["A"].float())
        err = ((m - exp).abs() / exp.abs().clamp_min(1e-3)).max().item()
        worst = max(worst, err)
        assert err < 1e-2, f"verify failed {k}: rel err {err}"
        assert not torch.equal(m, w), f"{k} unchanged after merge"
    print(f"verified {len(pairs)} merged tensors, worst relative error {worst:.2e} (bf16 rounding)", flush=True)

    for fn in COPY_FILES:
        src = os.path.join(a.base, fn)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(a.out, fn))
    rel = sorted(s["rel_delta"] for s in stats)
    info = {
        "method": "direct tensor merge, W + (alpha/r) * B @ A in fp32, rounded once to bf16",
        "adapter_dir": os.path.abspath(a.adapter),
        "adapter_sha256": sha256(os.path.join(a.adapter, "adapter_model.safetensors")),
        "adapter_base_model": cfg.get("base_model_name_or_path"),
        "base_dir": os.path.abspath(a.base),
        "base_shards_sha256": {s: sha256(os.path.join(a.base, s)) for s in sorted(set(weight_map.values()))},
        "r": cfg["r"], "lora_alpha": cfg["lora_alpha"], "scale": scale, "use_rslora": bool(cfg.get("use_rslora")),
        "n_pairs": len(pairs), "target_modules": cfg.get("target_modules"),
        "rel_delta_norm": {"min": rel[0], "median": rel[len(rel) // 2], "max": rel[-1]},
        "verify_worst_rel_err": worst, "peak_ram_gb": peak_rss_gb(), "seconds": round(time.time() - t0),
        "torch": torch.__version__, "python": sys.version.split()[0], "date": time.strftime("%Y-%m-%d %H:%M"),
    }
    with open(os.path.join(a.out, "merge_info.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(info, f, indent=1)
    print(json.dumps({k: v for k, v in info.items() if k != "base_shards_sha256"}, indent=1))


if __name__ == "__main__":
    main()
