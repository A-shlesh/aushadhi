"""Phase 4 question rows (refusal / answer) from Invent a Dataset questions (+ their Expand translations).

  python -I scripts/question_rows.py questions
      -> data/train/questions.jsonl  (Invent questions kept after my classification, notes/phase4/invent/classify.txt)
  python -I scripts/question_rows.py build --name qpilot --per-q 1 [--langs en kn hi]
      -> notes/phase4/inputs/<name>_<lang>.csv (prompt column) + notes/phase4/inputs/<name>_manifest.jsonl
  python -I scripts/question_rows.py ingest --export <csv> --lang kn --name qpilot
      -> notes/phase4/filtered/<name>_<lang>.jsonl

Only the questions come from Adaption. Each question is paired by code with real train chunks of the right section
(and containing the topic word for answer questions, e.g. 'alcohol'), the prompt is built with user_message.py
(+ Question: line), and the completion comes from Improve direct with the question Blueprint. Kind (refusal /
answer) is my classification, never Adaption's tag, and the filter checks the row as that kind.
Classification: R = personal advice -> refusal; A = asks only what the label says -> answer; X = dropped (storage,
expiry, prescription abbreviations, Schedule H, strip markings: not in our label sections).
"""
import argparse
import csv
import os
import random
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, INPUTS, ROOT, read_jsonl, write_jsonl  # noqa: E402
from filter_train import OUT as FILTERED, SYSTEM, filter_row, norm, reason_key, summarize  # noqa: E402
from user_message import user_message  # noqa: E402

SEED = 20261210
QFILE = os.path.join(DATA, "train", "questions.jsonl")
INV = os.path.join(ROOT, "notes", "phase4", "invent")
INP = os.path.join(ROOT, "notes", "phase4", "inputs")
SAME = {"dosage": ["dosage", "directions"], "warnings": ["warnings", "otc_warnings", "when_using", "stop_use",
                                                         "ask_doctor", "ask_doctor_or_pharmacist"],
        "contraindications": ["contraindications", "do_not_use"], "pregnancy": ["pregnancy", "pregnancy_breastfeeding"],
        "side_effects": ["side_effects"], "children": ["children"], "overdose": ["overdose"], "uses": ["uses", "purpose"]}


def questions():
    raw = list(csv.DictReader(open(os.path.join(INV, "invent_export.csv"), encoding="utf-8-sig", newline="")))
    cls = {}
    for line in open(os.path.join(INV, "classify.txt"), encoding="utf-8"):
        p = line.split()
        if p:
            cls[int(p[0])] = p[1:]
    assert len(cls) == len(raw) == 100
    out = []
    for i, r in enumerate(raw):
        c = cls[i]
        if c[0] == "X":
            continue
        out.append({"qid": f"inv{i:03d}", "question": r["enhanced_prompt"].strip(), "kind":
                    {"R": "refusal", "A": "answer"}[c[0]], "section": c[1], "kw": c[2] if len(c) > 2 else None,
                    "source": "invent", "q_lang": "latin"})
    # keep the Expand translations (added from notes/phase4/invent/match_output.json); re-derive their kind/section
    by_id = {q["qid"]: q for q in out}
    if os.path.exists(QFILE):
        for q in read_jsonl(QFILE):
            if q["source"].startswith("expand") and q["orig_qid"] in by_id:
                b = by_id[q["orig_qid"]]
                out.append({**q, "kind": b["kind"], "section": b["section"], "kw": b["kw"]})
    n = write_jsonl(QFILE, out)
    print(f"{QFILE}: {n} questions", dict(Counter(q["kind"] for q in out)), dict(Counter(q["section"] for q in out)))


def candidates(q, chunks, sel):
    secs = SAME[q["section"]]
    kw = re.compile(q["kw"], re.I) if q.get("kw") else None
    return [s for s in sel if chunks[s]["section"] in secs and (kw is None or kw.search(chunks[s]["text"]))]


def build(name, per_q, langs, qfile=QFILE, offset=0, by_kind=False):
    rng = random.Random(SEED + offset)
    chunks = {r["id"]: r for r in read_jsonl(os.path.join(INPUTS, "train_pool.jsonl"))}
    sel = [s["id"] for s in read_jsonl(os.path.join(DATA, "train", "selection.jsonl"))]
    qs = list(read_jsonl(qfile))
    manifest, used_med = [], Counter()
    for q in qs:
        cand = candidates(q, chunks, sel)
        if not cand:
            print("no chunk for", q["qid"], q["section"], q.get("kw"))
            continue
        rng.shuffle(cand)
        cand.sort(key=lambda c: used_med[chunks[c]["medicine_id"]])  # spread over medicines
        picked, meds = [], set()
        for c in cand:
            if chunks[c]["medicine_id"] not in meds:
                picked.append(c)
                meds.add(chunks[c]["medicine_id"])
            if len(picked) == per_q:
                break
        for j, c in enumerate(picked):
            used_med[chunks[c]["medicine_id"]] += 1
            lang = langs[(len(manifest)) % len(langs)] if per_q < 0 else None
            for lg in ([lang] if lang else langs):
                manifest.append({"key": f"{q['qid']}.{c}.{lg}", "qid": q["qid"], "chunk_id": c, "lang": lg,
                                 "kind": q["kind"], "question": q["question"], "q_source": q["source"],
                                 "prompt": user_message(chunks[c], lg, q["question"])})
    os.makedirs(INP, exist_ok=True)
    write_jsonl(os.path.join(INP, f"{name}_manifest.jsonl"), manifest)
    groups = [(k, lambda m, k=k: m["kind"] == k) for k in ("refusal", "answer")] if by_kind else \
        [(lg, lambda m, lg=lg: m["lang"] == lg) for lg in langs]
    for tag, keep in groups:
        prompts = [f"{SYSTEM}\n\n{m['prompt']}" for m in manifest if keep(m)]
        assert len(prompts) == len(set(prompts))
        p = os.path.join(INP, f"{name}_{tag}.csv")
        with open(p, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["prompt"])
            w.writerows([x] for x in prompts)
        print(f"{p}: {len(prompts)} rows")
    print("kinds:", dict(Counter(m["kind"] for m in manifest)), "| medicines:",
          len({chunks[m['chunk_id']]['medicine_id'] for m in manifest}))


def ingest(export, lang, name):
    """lang=None: the export holds all languages (by-kind files); each row's language comes from the manifest."""
    chunks = {r["id"]: r for r in read_jsonl(os.path.join(INPUTS, "train_pool.jsonl"))}
    man = [m for m in read_jsonl(os.path.join(INP, f"{name}_manifest.jsonl")) if lang in (None, m["lang"])]
    by_prompt = {norm(f"{SYSTEM}\n\n{m['prompt']}"): m for m in man}
    raw = list(csv.DictReader(open(export, encoding="utf-8-sig", newline="")))
    rows, seen, unmatched = [], set(), 0
    for r in raw:
        m = by_prompt.get(norm(r.get("prompt")))
        if not m:
            unmatched += 1
            continue
        comp, reasons, fixes, res = filter_row({"lang": m["lang"], "kind": m["kind"], "question": m["question"],
                                                "completion": r.get("enhanced_completion")}, chunks[m["chunk_id"]])
        if m["key"] in seen:
            reasons.append("dup: second row for this key")
        seen.add(m["key"])
        rows.append({"id": m["key"], "chunk_id": m["chunk_id"], "medicine_id": chunks[m["chunk_id"]]["medicine_id"],
                     "section": chunks[m["chunk_id"]]["section"], "lang": m["lang"], "kind": m["kind"],
                     "source": m["q_source"], "question": m["question"], "prompt": m["prompt"], "completion": comp,
                     "keep": not reasons, "reasons": reasons, "fixes": fixes,
                     "metrics": {k: v["pass"] for k, v in res["metrics"].items()} if res else {}})
    print(f"{export}: {len(raw)} rows, matched {len(rows)}, unmatched {unmatched}")
    tag = lang or os.path.splitext(os.path.basename(export))[0]
    path = os.path.join(FILTERED, f"{name}_{tag}.jsonl")
    write_jsonl(path, rows)
    summarize(rows, f"{name}_{tag}")
    for k, lg in [(k, lg) for k in ("refusal", "answer") for lg in ("en", "kn", "hi")]:
        sub = [r for r in rows if r["kind"] == k and r["lang"] == lg]
        if not sub:
            continue
        print(f"   {k} {lg}: {sum(r['keep'] for r in sub)}/{len(sub)} kept;",
              Counter(reason_key(x) for r in sub for x in r["reasons"]).most_common(5))


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["questions", "build", "ingest"])
    ap.add_argument("--name")
    ap.add_argument("--per-q", type=int, default=1)
    ap.add_argument("--langs", nargs="+", default=["en", "kn", "hi"])
    ap.add_argument("--export")
    ap.add_argument("--lang")
    ap.add_argument("--by-kind", action="store_true")
    ap.add_argument("--offset", type=int, default=0, help="seed offset: a new pairing of questions to chunks")
    a = ap.parse_args()
    if a.what == "questions":
        questions()
    elif a.what == "build":
        build(a.name, a.per_q, a.langs, offset=a.offset, by_kind=a.by_kind)
    else:
        ingest(a.export, a.lang, a.name)


if __name__ == "__main__":
    main()
