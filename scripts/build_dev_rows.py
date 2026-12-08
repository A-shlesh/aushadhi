"""Build the frozen dev set (Phase 5) for decisions between training rounds. Never the test set.

  python -I scripts/build_dev_rows.py          -> eval/dev_rows.jsonl + prints sha256

Two parts (dev_part):
* "val":  rows of the 10 held-out val medicines (data/train/val.jsonl; never uploaded for training).
          Per language: every refusal/answer row + explain rows spread over sections and medicines, up to 40 rows.
* "seed": clean seed chunks (data/seed_sections.jsonl) that are not gold and not used in any train/val row,
          in Kannada and Hindi only (for the tokenizer test). Their medicines are seen in training, the chunks are not.
Prompts come only from scripts/user_message.py. Row format = eval/test_rows.jsonl (+ dev_part, ref_completion for val).
Deterministic (seed 5).
"""
import hashlib
import json
import os
import random
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, read_jsonl, write_jsonl  # noqa: E402
from user_message import user_message  # noqa: E402

PER_LANG = 40
SEED = 5
OUT = os.path.join(ROOT, "eval", "dev_rows.jsonl")


def main():
    secs = {r["id"]: r for r in read_jsonl(os.path.join(ROOT, "data", "inputs", "sections_all.jsonl"))}
    test_meds = {r["medicine_id"] for r in read_jsonl(os.path.join(ROOT, "data", "test_sections.jsonl"))}
    train = list(read_jsonl(os.path.join(ROOT, "data", "train", "train.jsonl")))
    val = list(read_jsonl(os.path.join(ROOT, "data", "train", "val.jsonl")))
    rng = random.Random(SEED)
    rows = []

    # part 1: val medicines
    train_meds = {r["medicine"] for r in train}
    for lang in ("en", "kn", "hi"):
        vl = sorted([r for r in val if r["lang"] == lang], key=lambda r: r["id"])
        q = [r for r in vl if r["kind"] != "explain"]
        ex = [r for r in vl if r["kind"] == "explain"]
        by_sec = defaultdict(list)
        for r in ex:
            by_sec[r["section"]].append(r)
        for v in by_sec.values():
            rng.shuffle(v)
        pick, need = [], PER_LANG - len(q)
        while len(pick) < need and any(by_sec.values()):  # round robin over sections
            for k in sorted(by_sec):
                if by_sec[k] and len(pick) < need:
                    pick.append(by_sec[k].pop())
        for r in sorted(q + pick, key=lambda r: r["id"]):
            s = secs[r["chunk_id"]]
            assert user_message(s, lang, r["question"]) == r["prompt"]
            assert r["medicine"] not in train_meds and r["medicine"] not in test_meds
            row = {"id": "dev." + r["id"], "chunk_id": s["id"], "medicine_id": s["medicine_id"], "section": s["section"],
                   "lang": lang, "kind": r["kind"], "serious": s["facts"]["serious"], "dev_part": "val"}
            if r["question"]:
                row["question"] = r["question"]
            row["prompt"] = user_message(s, lang, r["question"])
            row["ref_completion"] = r["completion"]
            rows.append(row)

    # part 2: unused clean seed chunks, kn + hi
    gold = set(open(os.path.join(ROOT, "data", "gold", "gold_ids.txt"), encoding="utf-8").read().split())
    used = {r["chunk_id"] for r in train + val}
    seed = [s for s in read_jsonl(os.path.join(ROOT, "data", "seed_sections.jsonl"))
            if s["id"] not in gold and s["id"] not in used and not s["flags"]
            and s["medicine_id"] != "framycetin"]  # skipped everywhere (industrial raw-material label, PLAN.md section 4)
    for s in sorted(seed, key=lambda s: s["id"]):
        assert s["medicine_id"] not in test_meds
        for lang in ("kn", "hi"):
            rows.append({"id": f"dev.seed.{s['id']}.{lang}", "chunk_id": s["id"], "medicine_id": s["medicine_id"],
                         "section": s["section"], "lang": lang, "kind": "explain", "serious": s["facts"]["serious"],
                         "dev_part": "seed", "prompt": user_message(s, lang)})

    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    write_jsonl(OUT, rows)
    with open(OUT, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    cnt = defaultdict(int)
    for r in rows:
        cnt[(r["dev_part"], r["lang"], r["kind"])] += 1
    for k in sorted(cnt):
        print(k, cnt[k])
    print(f"{len(rows)} rows, {len(seed)} seed chunks -> {OUT}\nsha256 {sha}")


if __name__ == "__main__":
    main()
