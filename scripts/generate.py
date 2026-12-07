"""Generate label explanations for rows with a GGUF model through llama.cpp's llama-server (stdlib only).

Same runtime + settings for the baseline and (later) the trained model: only the config changes.

  python -I scripts/generate.py --config configs/qwen3.5-4b.json --system prompts/system_prompt.txt \
      --name baseline_4b --rows data/test_rows.jsonl [--out-dir eval/predictions] [--limit 5]

* Starts llama-server itself (or use --url to reuse a running one), waits for /health.
* Sends each row as one chat turn: system = the system prompt file, user = the row's `prompt` (unchanged).
* Fixed sampling settings from the config (temperature, top_p, top_k, min_p, repeat_penalty, max_tokens, seed);
  one request at a time (one server slot) so results are reproducible.
* Thinking: the config's `chat_template_kwargs` (e.g. {"enable_thinking": false}) is sent with every request.
* Writes <out-dir>/<name>.jsonl  ({id, lang, output, n_tokens, ms, tok/s}) — resumable, rows already done
  are skipped — and <out-dir>/<name>.meta.json with every setting, the model file + sha256,
  the llama.cpp build, the system prompt file + sha256 and timing stats.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, read_jsonl  # noqa: E402

PRED_DIR = os.path.join(ROOT, "eval", "predictions")


def sha256(path, cache=True):
    side = path + ".sha256"
    if cache and os.path.exists(side) and os.path.getmtime(side) >= os.path.getmtime(path):
        return open(side).read().split()[0]
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    d = h.hexdigest()
    if cache:
        try:
            with open(side, "w") as f:
                f.write(d + "  " + os.path.basename(path) + "\n")
        except OSError:
            pass
    return d


def http(url, payload=None, timeout=900):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def wait_health(url, proc=None, timeout=300):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc is not None and proc.poll() is not None:
            raise RuntimeError("llama-server exited early; see its log")
        try:
            if http(url + "/health", timeout=5).get("status") == "ok":
                return
        except (urllib.error.URLError, ConnectionError, TimeoutError, json.JSONDecodeError):
            pass
        time.sleep(1)
    raise TimeoutError("llama-server did not become healthy")


def resolve(p):
    """Absolute path, or relative to the repo root; if missing there, look in the root's parent folders
    (models/ and tools/ live in the main project folder, also when running from a git worktree)."""
    if os.path.isabs(p):
        return p
    d = ROOT
    while True:
        cand = os.path.join(d, p)
        if os.path.exists(cand):
            return os.path.normpath(cand)
        up = os.path.dirname(d)
        if up == d:
            return os.path.normpath(os.path.join(ROOT, p))
        d = up


def server_version(server):
    try:
        v = subprocess.run([server, "--version"], capture_output=True, text=True, timeout=60)
        vl = (v.stdout + v.stderr).strip().splitlines()
        return " ".join(x.strip() for x in vl if "version" in x or "built with" in x)
    except Exception as ex:  # noqa: BLE001
        return f"unknown ({ex})"


def main():
    for stream in (sys.stdout, sys.stderr):  # Kannada/Hindi in progress lines on a cp1252 console
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--system", required=True, help="system prompt file")
    ap.add_argument("--name", required=True, help="run name -> <out-dir>/<name>.jsonl")
    ap.add_argument("--rows", nargs="+", required=True, help="JSONL files with {id, prompt, ...}")
    ap.add_argument("--out-dir", default=PRED_DIR)
    ap.add_argument("--url", help="use an already running llama-server (e.g. http://127.0.0.1:8089)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--placement", choices=["system", "user"], default="system",
                    help="system: system prompt in the system role (baseline). user: no system role, the system "
                         "prompt + a blank line + the row prompt as one user message (how AutoScientist trained)")
    a = ap.parse_args()

    cfg_path = os.path.abspath(a.config)
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    model = resolve(cfg["model_path"])
    server = resolve(cfg["server_bin"])
    system = open(a.system, encoding="utf-8").read().strip()
    s = cfg["sampling"]
    tmpl = cfg.get("chat_template_kwargs", {})

    out_dir = os.path.abspath(a.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, a.name + ".jsonl")
    meta_path = os.path.join(out_dir, a.name + ".meta.json")
    done = {}
    if os.path.exists(out_path):
        done = {r["id"]: r for r in read_jsonl(out_path)}
    rows = [r for p in a.rows for r in read_jsonl(p)]
    if a.limit:
        rows = rows[:a.limit]
    todo = [r for r in rows if r["id"] not in done]
    print(f"{len(rows)} rows, {len(done)} already done, {len(todo)} to generate", flush=True)

    proc, url, log = None, a.url, None
    version, n_sys = None, None
    if not url:
        port = cfg.get("port", 8089)
        url = f"http://127.0.0.1:{port}"
        log = open(os.path.join(out_dir, a.name + ".server.log"), "w", encoding="utf-8")
        cmd = [server, "-m", model, "--port", str(port), "-t", str(cfg.get("threads", 8)),
               "-c", str(cfg.get("ctx", 4096)), "-np", "1", "--no-webui"] + cfg.get("server_args", [])
        version = server_version(server)
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    try:
        wait_health(url, proc)
        try:
            n_sys = len(http(url + "/tokenize", {"content": system})["tokens"])
        except Exception:  # noqa: BLE001
            pass
        t_start = time.time()
        with open(out_path, "a", encoding="utf-8", newline="\n") as f:
            for i, r in enumerate(todo):
                if a.placement == "user":
                    messages = [{"role": "user", "content": f"{system}\n\n{r['prompt']}"}]
                else:
                    messages = [{"role": "system", "content": system}, {"role": "user", "content": r["prompt"]}]
                payload = {
                    "messages": messages,
                    "chat_template_kwargs": tmpl,
                    "temperature": s["temperature"], "top_p": s["top_p"], "top_k": s.get("top_k", 40),
                    "min_p": s.get("min_p", 0.0), "repeat_penalty": s.get("repeat_penalty", 1.0),
                    "max_tokens": s["max_tokens"], "seed": s["seed"], "cache_prompt": True, "stream": False,
                }
                t0 = time.time()
                resp = http(url + "/v1/chat/completions", payload)
                ms = int((time.time() - t0) * 1000)
                m = resp["choices"][0]["message"]
                msg = m.get("content") or ""
                tim = resp.get("timings") or {}
                rec = {"id": r["id"], "lang": r.get("lang"), "output": msg.strip(),
                       "reasoning": (m.get("reasoning_content") or "").strip(),
                       "finish": resp["choices"][0].get("finish_reason"),
                       "n_tokens": resp.get("usage", {}).get("completion_tokens"), "ms": ms,
                       "tok_per_s": tim.get("predicted_per_second"),
                       "prompt_tok_per_s": tim.get("prompt_per_second")}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                done[r["id"]] = rec
                el = time.time() - t_start
                print(f"  {i + 1}/{len(todo)}  {el / (i + 1):.1f}s/row  last: {msg.strip()[:90]!r}", flush=True)
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(30)
            except subprocess.TimeoutExpired:
                proc.kill()
        if log:
            log.close()

    recs = [done[r["id"]] for r in rows if r["id"] in done]
    ms = sorted(x["ms"] for x in recs)
    tps = sorted(x["tok_per_s"] for x in recs if x.get("tok_per_s"))
    meta = {
        "name": a.name, "config_file": os.path.relpath(cfg_path, ROOT).replace("\\", "/"),
        "model_name": cfg["model_name"], "model_file": os.path.basename(model), "model_sha256": sha256(model),
        "quant": cfg.get("quant"), "runtime": "llama.cpp llama-server (CPU)", "llama_cpp_version": version
        or cfg.get("llama_cpp_build"), "threads": cfg.get("threads"), "ctx": cfg.get("ctx"),
        "sampling": s, "chat_template_kwargs": tmpl,
        "system_prompt_file": os.path.relpath(os.path.abspath(a.system), ROOT).replace("\\", "/"),
        "system_prompt_sha256": hashlib.sha256(system.encode("utf-8")).hexdigest(),
        "system_prompt_tokens": n_sys, "prompt_placement": a.placement,
        "rows_files": [os.path.relpath(os.path.abspath(p), ROOT).replace("\\", "/") for p in a.rows],
        "n_rows": len(recs), "ms_per_row_median": ms[len(ms) // 2] if ms else None,
        "ms_per_row_mean": int(sum(ms) / len(ms)) if ms else None,
        "gen_tok_per_s_median": round(tps[len(tps) // 2], 2) if tps else None,
        "truncated_rows": sum(1 for x in recs if x.get("finish") == "length"),
        "rows_with_reasoning": sum(1 for x in recs if x.get("reasoning")),
        "date": time.strftime("%Y-%m-%d %H:%M"),
    }
    with open(meta_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(meta, f, indent=1, ensure_ascii=False)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
