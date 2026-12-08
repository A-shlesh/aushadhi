"""Phase 4 Forge-style question rows: Adaption Improve Data Quality from unstructured label text.

  python -I scripts/forge_rows.py build --n 60 --name forge_chunks_60
      -> notes/phase4/forge/<name>.csv  (one column "text" = one clean train chunk with its medicine + section)
  python -I scripts/forge_rows.py ingest --export <export.csv> --name forge_pilot
      -> notes/phase4/filtered/<name>.jsonl (question rows, filtered)

First try (whole openFDA label documents, one row per document) failed: 10 rows, 5 refusals/meta text, one
invented set_id, questions not tied to a label piece. So each row is now one label chunk: Adaption writes a
patient question (enhanced_prompt) and an answer (enhanced_completion). By code: the row is joined back to its
chunk by exact text, the question is taken from Adaption, the prompt is rebuilt with user_message.py
(+ Question: line, Language: English), and the answer must pass filter_train.py as an "answer" row.
Chunks come from the selection, not the pilot chunks, OTC + patient-facing sections first.
"""
import argparse
import csv
import os
import random
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, INPUTS, ROOT, read_jsonl, write_jsonl  # noqa: E402
from filter_train import OUT as FILTERED, filter_row, reason_key  # noqa: E402
from user_message import user_message  # noqa: E402

SEED = 20261209
OUT = os.path.join(ROOT, "notes", "phase4", "forge")
SECTIONS = ["dosage", "directions", "uses", "contraindications", "do_not_use", "warnings", "otc_warnings", "stop_use",
            "when_using", "ask_doctor", "ask_doctor_or_pharmacist", "side_effects", "overdose", "pregnancy",
            "pregnancy_breastfeeding", "children", "boxed_warning", "purpose"]


def doc_text(chunk):
    return f"Medicine: {chunk['name_in']}\nLabel section: {chunk['section_title']}\n{chunk['text']}"


def build(n, name):
    rng = random.Random(SEED)
    chunks = {r["id"]: r for r in read_jsonl(os.path.join(INPUTS, "train_pool.jsonl"))}
    sel = [s for s in read_jsonl(os.path.join(DATA, "train", "selection.jsonl")) if not s["pilot"]]
    rng.shuffle(sel)
    sel.sort(key=lambda s: (s["rx_otc"] != "OTC", SECTIONS.index(s["section"]) > 6))
    picked, meds = [], Counter()
    for s in sel:  # one chunk per medicine first
        if len(picked) < n and meds[s["medicine_id"]] == 0:
            picked.append(s["id"])
            meds[s["medicine_id"]] += 1
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, f"{name}.csv")
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["text"])
        w.writerows([doc_text(chunks[i])] for i in picked)
    back = list(csv.DictReader(open(p, encoding="utf-8", newline="")))
    assert len(back) == len(picked)
    print(f"{p}: {len(picked)} rows / {len(meds)} medicines;",
          dict(Counter(chunks[i]["section"] for i in picked).most_common()))


def norm(s):
    return re.sub(r"\s+", " ", (s or "").replace("\r\n", "\n")).strip()


def clean_question(q):
    q = (q or "").strip().strip('"').strip()
    q = re.sub(r"^(?:prompt|question|patient question)\s*:\s*", "", q, flags=re.I)
    return q


def ingest(export, name):
    chunks = {r["id"]: r for r in read_jsonl(os.path.join(INPUTS, "train_pool.jsonl"))}
    by_text = {norm(doc_text(c)): cid for cid, c in chunks.items()}
    raw = list(csv.DictReader(open(export, encoding="utf-8-sig", newline="")))
    rows, unmatched = [], 0
    for r in raw:
        cid = by_text.get(norm(r.get("text")))
        if not cid:
            unmatched += 1
            continue
        q = clean_question(r.get("enhanced_prompt"))
        comp_raw = (r.get("enhanced_completion") or "").replace("\r\n", "\n").strip()
        how = "prompt"
        if not (q.endswith("?") and len(q.split()) <= 40 and "\n" not in q):
            # Adaption put the question in the completion: 'Question?\nAnswer' or 'Prompt: Q\n\nCompletion: A'
            m = re.match(r"(?is)^\s*(?:\*\*)?(?:prompt|question|patient question)?\s*:?\s*(?:\*\*)?\s*([^\n]{5,250}\?)\s*\n+"
                         r"(?:\s*(?:\*\*)?(?:completion|answer)\s*:?\s*(?:\*\*)?\s*)?(.*)$", comp_raw)
            if m:
                q, comp_raw, how = clean_question(m.group(1)), m.group(2).strip(), "completion"
        pre = []
        if not q or len(q.split()) > 40 or "\n" in q or not q.endswith("?"):
            pre.append(f"question: not one short question ({q[:60]!r})")
        comp, reasons, fixes, res = filter_row({"lang": "en", "kind": "answer", "question": q,
                                                "completion": comp_raw}, chunks[cid])
        if how == "completion":
            fixes.append("question taken from the completion's first line")
        reasons = pre + reasons
        rows.append({"id": f"{cid}.en.forge", "chunk_id": cid, "medicine_id": chunks[cid]["medicine_id"],
                     "section": chunks[cid]["section"], "lang": "en", "kind": "answer", "source": "forge",
                     "question": q, "prompt": user_message(chunks[cid], "en", q), "completion": comp,
                     "keep": not reasons, "reasons": reasons, "fixes": fixes})
    path = os.path.join(FILTERED, f"{name}.jsonl")
    write_jsonl(path, rows)
    kept = sum(r["keep"] for r in rows)
    print(f"{export}: {len(raw)} rows, matched {len(rows)}, unmatched {unmatched}, kept {kept}")
    print("top reasons:", Counter(reason_key(x) for r in rows for x in r["reasons"]).most_common(10))
    print("->", path)


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["build", "ingest"])
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--name", required=True)
    ap.add_argument("--export")
    a = ap.parse_args()
    build(a.n, a.name) if a.what == "build" else ingest(a.export, a.name)


if __name__ == "__main__":
    main()
