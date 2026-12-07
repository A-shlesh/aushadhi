"""Merged HF dir -> f16 GGUF -> Q4_K_M GGUF (+ sha256 files and a JSON record). Run with the merge venv:

  .venv-merge/Scripts/python -I scripts/make_gguf.py --merged models/merged-test --name aushadhi-test

* Converter: tools/llama.cpp-b12843/convert_hf_to_gguf.py (source of the same tag as our llama.cpp build,
  with its own gguf-py), text model only (vision tower dropped), --no-mtp (no speculative-decoding head,
  so phone apps with older llama.cpp load it), --outtype f16.
* Quantizer: tools/llama.cpp/llama-quantize.exe <f16> <out> Q4_K_M.
* Writes models/<name>-f16.gguf (deleted afterwards unless --keep-f16), models/<name>-Q4_K_M.gguf,
  <file>.sha256 next to each GGUF, and models/<name>.gguf_info.json (versions, sizes, sha256, times).
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    d = h.hexdigest()
    with open(path + ".sha256", "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{d}  {os.path.basename(path)}\n")
    return d


def run(cmd, log):
    print("$ " + " ".join(cmd), flush=True)
    t = time.time()
    with open(log, "w", encoding="utf-8") as lf:
        p = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT)
    if p.returncode:
        tail = open(log, encoding="utf-8", errors="replace").read()[-3000:]
        sys.exit(f"FAILED ({p.returncode}): {' '.join(cmd)}\n--- last lines of {log} ---\n{tail}")
    return round(time.time() - t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--merged", required=True, help="merged HF dir (scripts/merge_lora.py output)")
    ap.add_argument("--name", required=True, help="output base name, e.g. aushadhi-4b")
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "models"))
    ap.add_argument("--quant", default="Q4_K_M")
    ap.add_argument("--llama-src", default=os.path.join(ROOT, "tools", "llama.cpp-b12843"))
    ap.add_argument("--llama-bin", default=os.path.join(ROOT, "tools", "llama.cpp"))
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--keep-f16", action="store_true")
    a = ap.parse_args()

    os.makedirs(a.out_dir, exist_ok=True)
    f16 = os.path.join(a.out_dir, f"{a.name}-f16.gguf")
    q = os.path.join(a.out_dir, f"{a.name}-{a.quant}.gguf")
    conv = os.path.join(a.llama_src, "convert_hf_to_gguf.py")
    quant_bin = os.path.join(a.llama_bin, "llama-quantize.exe" if os.name == "nt" else "llama-quantize")
    assert os.path.exists(conv), f"missing {conv} (unzip llama.cpp source of the build's tag, see docs/MERGE_GGUF.md)"

    # -E -s, not -I: the converter imports its own conversion/ package and gguf-py from its folder
    t_conv = run([sys.executable, "-E", "-s", conv, a.merged, "--outtype", "f16", "--no-mtp", "--outfile", f16],
                 os.path.join(a.out_dir, f"{a.name}.convert.log"))
    t_quant = run([quant_bin, f16, q, a.quant, str(a.threads)], os.path.join(a.out_dir, f"{a.name}.quantize.log"))
    v = subprocess.run([os.path.join(a.llama_bin, "llama-server.exe" if os.name == "nt" else "llama-server"),
                        "--version"], capture_output=True, text=True)
    info = {
        "merged_dir": os.path.abspath(a.merged),
        "merge_info": json.load(open(os.path.join(a.merged, "merge_info.json")))
        if os.path.exists(os.path.join(a.merged, "merge_info.json")) else None,
        "converter": conv, "converter_args": "--outtype f16 --no-mtp",
        "llama_cpp": " ".join(x.strip() for x in (v.stdout + v.stderr).splitlines() if "version" in x),
        "f16": {"file": os.path.basename(f16), "bytes": os.path.getsize(f16), "sha256": sha256(f16),
                "seconds": t_conv},
        "quant": {"type": a.quant, "file": os.path.basename(q), "bytes": os.path.getsize(q), "sha256": sha256(q),
                  "seconds": t_quant},
        "date": time.strftime("%Y-%m-%d %H:%M"),
    }
    if not a.keep_f16:
        os.remove(f16)
        os.remove(f16 + ".sha256")
        info["f16"]["deleted"] = True
    with open(os.path.join(a.out_dir, f"{a.name}.gguf_info.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(info, f, indent=1)
    print(json.dumps({k: info[k] for k in ("llama_cpp", "f16", "quant")}, indent=1))


if __name__ == "__main__":
    main()
