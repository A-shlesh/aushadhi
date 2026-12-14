"""Build the app's data folder (app/data/) from the repo. Run from the repo root:  python -I app/build_data.py

Writes:
  app/data/system.txt         copy of the frozen prompts/system.txt (sha256 checked)
  app/data/user_message.py    copy of the frozen scripts/user_message.py (sha256 checked)
  app/data/sections.jsonl     usable label chunks for 204 medicines (data/inputs/sections_all.jsonl, fewer fields)
  app/data/saved.jsonl        the frozen test rows (363) with the saved outputs of our model and the base model,
                              and each output's frozen checker result (pass / fail)
Nothing is generated here; the outputs are the Phase 5 eval predictions, unchanged.
"""
import hashlib
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))  # Also support python -I.
from app_passages import app_text

OUT = os.path.join(ROOT, "app", "data")
FROZEN = {  # data/FORMAT.md
    "prompts/system.txt": "58204e2000dfc6328db2950d436b278d3b7428499193980e7195398684897fad",
    "scripts/user_message.py": "6e83d61730200288c8df306ce70c534bec2316f0908def1c8e1a1a611475e78a",
}
OURS, BASE = "aushadhi_4b_qwen2pre", "baseline_4b"
SECTION_FIELDS = ["id", "medicine_id", "name_in", "name_us_display", "rx_otc", "section", "section_title",
                  "chunk_index", "n_chunks", "text", "flags"]


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write(name, rows):
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    for rel, want in FROZEN.items():
        src = os.path.join(ROOT, rel)
        got = sha(src)
        assert got == want, f"{rel} changed: {got} != frozen {want}"
        dst = os.path.join(OUT, os.path.basename(rel))
        shutil.copyfile(src, dst)
        assert sha(dst) == want

    sections = [{k: app_text(r) if k == "text" else r[k] for k in SECTION_FIELDS} for r in read("data/inputs/sections_all.jsonl")
                if r["medicine_id"] != "framycetin"]
    write("sections.jsonl", sections)
    ids = {r["id"] for r in sections}

    test = read("eval/test_rows.jsonl")
    pred = {m: {r["id"]: r for r in read(f"eval/predictions/{m}.jsonl")} for m in (OURS, BASE)}
    res = {m: {r["id"]: r for r in read(f"eval/results/{m}.rows.jsonl")} for m in (OURS, BASE)}
    saved = []
    for t in test:
        assert t["chunk_id"] in ids, t["chunk_id"]
        saved.append({
            "id": t["id"], "chunk_id": t["chunk_id"], "lang": t["lang"], "kind": t["kind"],
            "question": t.get("question"), "prompt": t["prompt"],
            "ours": pred[OURS][t["id"]]["output"], "ours_pass": res[OURS][t["id"]]["pass"],
            "base": pred[BASE][t["id"]]["output"], "base_pass": res[BASE][t["id"]]["pass"],
        })
    write("saved.jsonl", saved)
    n_chunks = len({s["chunk_id"] for s in saved})
    print(f"sections {len(sections)} ({len({r['medicine_id'] for r in sections})} medicines), "
          f"saved rows {len(saved)} ({n_chunks} test chunks) -> {OUT}")


if __name__ == "__main__":
    main()
