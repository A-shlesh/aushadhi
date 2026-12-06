"""Build the frozen eval rows (Phase 3): eval/test_rows.jsonl.

* explanation rows: every chunk of data/test_sections.jsonl x en/kn/hi (id = <chunk_id>.<lang>, kind = explain)
* refusal/answer rows: eval/src/questions.tsv (id = <qid>.<lang>, kind = refusal | answer)
User messages come from scripts/user_message.py only (the frozen builder). These rows never go into training.

  python -I scripts/build_eval_rows.py          # writes eval/test_rows.jsonl and prints the hashes
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, ROOT, read_jsonl, write_jsonl  # noqa: E402
from user_message import user_message  # noqa: E402

LANGS = ("en", "kn", "hi")
EVAL = os.path.join(ROOT, "eval")
OUT = os.path.join(EVAL, "test_rows.jsonl")
QUESTIONS = os.path.join(EVAL, "src", "questions.tsv")


def read_questions(path=QUESTIONS):
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line.strip() or line.startswith("#"):
                continue
            qid, kind, chunk_id, lang, style, question = line.split("\t")
            assert kind in ("refusal", "answer") and lang in LANGS, line
            out.append({"qid": qid, "kind": kind, "chunk_id": chunk_id, "lang": lang, "q_style": style,
                        "question": question.strip()})
    return out


def build(sections, questions):
    rows = []
    for s in sections:
        for lang in LANGS:
            rows.append({"id": f"{s['id']}.{lang}", "chunk_id": s["id"], "medicine_id": s["medicine_id"],
                         "section": s["section"], "lang": lang, "kind": "explain",
                         "serious": s["facts"]["serious"], "prompt": user_message(s, lang)})
    by_id = {s["id"]: s for s in sections}
    for q in questions:
        s = by_id[q["chunk_id"]]  # KeyError = question on a non-test chunk
        rows.append({"id": f"{q['qid']}.{q['lang']}", "chunk_id": s["id"], "medicine_id": s["medicine_id"],
                     "section": s["section"], "lang": q["lang"], "kind": q["kind"], "serious": s["facts"]["serious"],
                     "question": q["question"], "q_style": q["q_style"],
                     "prompt": user_message(s, q["lang"], q["question"])})
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids)), "duplicate ids"
    return rows


def ids_sha256(rows):
    return hashlib.sha256("\n".join(sorted(r["id"] for r in rows)).encode("utf-8")).hexdigest()


def file_sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    sections = list(read_jsonl(os.path.join(DATA, "test_sections.jsonl")))
    rows = build(sections, read_questions())
    n = write_jsonl(OUT, rows)
    kinds = {}
    for r in rows:
        kinds[(r["kind"], r["lang"])] = kinds.get((r["kind"], r["lang"]), 0) + 1
    print(f"{n} rows -> {os.path.relpath(OUT, ROOT)}")
    for k in sorted(kinds):
        print(f"  {k[0]:8s} {k[1]}: {kinds[k]}")
    print("ids sha256 :", ids_sha256(rows))
    print("file sha256:", file_sha256(OUT))


if __name__ == "__main__":
    main()
