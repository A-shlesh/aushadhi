"""Phase 4: build Adaption upload files (prompt column only) from the chunk selection.

  python -I scripts/phase4_inputs.py pilot                    -> notes/phase4/inputs/pilot_{en,kn,hi}.csv
  python -I scripts/phase4_inputs.py batch --lang kn --part 1 --start 0 --end 500
                                                              -> notes/phase4/inputs/batch_kn_1.csv

Prompt = prompts/system.txt + blank line + user_message.py (same layout as the AutoScientist test). Adaption's
"I don't have completion" mode fills the completion; exports are joined back by exact prompt text
(scripts/filter_train.py), and prompts are always rebuilt by our code.
Batches skip the pilot chunks (the pilot rows are already done) and keep the selection order.
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, INPUTS, ROOT, read_jsonl  # noqa: E402
from user_message import user_message  # noqa: E402

OUT = os.path.join(ROOT, "notes", "phase4", "inputs")
SELECTION = os.path.join(DATA, "train", "selection.jsonl")


def system_text():
    with open(os.path.join(ROOT, "prompts", "system.txt"), encoding="utf-8") as f:
        return f.read().strip()


def full_prompt(chunk, lang, question=None):
    return f"{system_text()}\n\n{user_message(chunk, lang, question)}"


def load_chunks():
    return {r["id"]: r for r in read_jsonl(os.path.join(INPUTS, "train_pool.jsonl"))}


def write_csv(path, prompts):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    assert len(prompts) == len(set(prompts)), "duplicate prompts"
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["prompt"])
        w.writerows([p] for p in prompts)
    back = list(csv.DictReader(open(path, encoding="utf-8", newline="")))
    assert [r["prompt"] for r in back] == prompts and all(p.strip() for p in prompts)
    print(f"{os.path.relpath(path, ROOT)}: {len(prompts)} rows, UTF-8 ok, {os.path.getsize(path)} bytes")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["pilot", "batch"])
    ap.add_argument("--lang", choices=["en", "kn", "hi"])
    ap.add_argument("--part", type=int)
    ap.add_argument("--start", type=int, default=0, help="first row of the non-pilot selection (0-based)")
    ap.add_argument("--end", type=int, default=None, help="end row (exclusive); default: all")
    a = ap.parse_args()
    chunks, sel = load_chunks(), list(read_jsonl(SELECTION))
    if a.what == "pilot":
        ids = [s["id"] for s in sel if s["pilot"]]
        for lang in ("en", "kn", "hi"):
            write_csv(os.path.join(OUT, f"pilot_{lang}.csv"), [full_prompt(chunks[i], lang) for i in ids])
    else:
        ids = [s["id"] for s in sel if not s["pilot"]]
        part = ids[a.start:a.end]
        write_csv(os.path.join(OUT, f"batch_{a.lang}_{a.part}.csv"), [full_prompt(chunks[i], a.lang) for i in part])


if __name__ == "__main__":
    main()
