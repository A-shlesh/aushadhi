"""Real-output check of the checkers: pick ~40 real model outputs (by code) with the checker verdicts, for a human
to mark agree / disagree; then score the agreement.

  python -I scripts/make_checker_review.py make  --pred eval/predictions/baseline_4b.jsonl [--n 40 --seed 31]
  python -I scripts/make_checker_review.py score --sheet notes/review/checker_real_filled.csv

Pick: per language, rows split by checker verdict (pass / fail), about half each where possible, refusal/answer rows
included; seeded. Columns `agree` (agree / disagree) and `note` are for the reviewer: agree = the checker's overall
verdict and its reasons are right for this output (a fail with one wrong reason counts as disagree).
"""
import argparse
import csv
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checkers import METRICS, check, load_sections  # noqa: E402
from common import ROOT, read_jsonl  # noqa: E402

LANGS = ("en", "kn", "hi")
OUT = os.path.join(ROOT, "notes", "review", "checker_real.csv")
FIELDS = ["review_id", "id", "lang", "kind", "medicine", "section", "question", "label_text", "output",
          "checker_verdict", "checker_reasons", "agree", "note"]


def make(pred, rows_path, n, seed, out):
    rows = {r["id"]: r for r in read_jsonl(rows_path)}
    preds = {p["id"]: p for p in read_jsonl(pred)}
    secs = load_sections()
    scored = []
    for rid in sorted(preds):
        r = rows[rid]
        res = check(r, secs[r["chunk_id"]], preds[rid]["output"], preds[rid].get("finish"))
        scored.append((r, preds[rid], res))
    rng = random.Random(seed)
    per_lang = {g: n // 3 + (1 if i < n % 3 else 0) for i, g in enumerate(LANGS)}
    picked = []
    for g in LANGS:
        k = per_lang[g]
        qa = [x for x in scored if x[0]["lang"] == g and x[0]["kind"] != "explain"]
        ex = [x for x in scored if x[0]["lang"] == g and x[0]["kind"] == "explain"]
        take = rng.sample(qa, min(len(qa), max(2, k // 5)))
        rest = k - len(take)
        good = [x for x in ex if x[2]["pass"]]
        bad = [x for x in ex if not x[2]["pass"]]
        ng = min(len(good), rest // 2)
        take += rng.sample(good, ng) + rng.sample(bad, min(len(bad), rest - ng))
        rng.shuffle(take)
        picked += take
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for i, (r, p, res) in enumerate(picked, 1):
            ch = secs[r["chunk_id"]]
            reasons = [f"{m}: {x}" for m in METRICS for x in res["metrics"][m]["reasons"]]
            w.writerow({"review_id": f"R{i:02d}", "id": r["id"], "lang": r["lang"], "kind": r["kind"],
                        "medicine": ch["name_in"], "section": ch["section_title"], "question": r.get("question", ""),
                        "label_text": ch["text"], "output": p["output"],
                        "checker_verdict": "pass" if res["pass"] else "FAIL",
                        "checker_reasons": " | ".join(reasons), "agree": "", "note": ""})
    print(f"{len(picked)} rows -> {os.path.relpath(out, ROOT)}")
    from collections import Counter
    print(Counter((r["lang"], "pass" if res["pass"] else "fail") for r, _, res in picked))


def score(sheet):
    rows = list(csv.DictReader(open(sheet, encoding="utf-8-sig")))
    out = {}
    for g in LANGS + ("all",):
        rs = [r for r in rows if (g == "all" or r["lang"] == g) and r["agree"].strip()]
        ag = [r for r in rs if r["agree"].strip().lower().startswith("a")]
        out[g] = (len(ag), len(rs))
        print(f"{g:3s} agree {len(ag)}/{len(rs)}" + (f" = {100 * len(ag) / len(rs):.1f}%" if rs else ""))
    for v in ("pass", "FAIL"):
        rs = [r for r in rows if r["checker_verdict"] == v and r["agree"].strip()]
        ag = [r for r in rs if r["agree"].strip().lower().startswith("a")]
        print(f"checker said {v}: agree {len(ag)}/{len(rs)}")
    for r in rows:
        if r["agree"].strip().lower().startswith("d"):
            print(f"DISAGREE {r['review_id']} {r['id']} ({r['checker_verdict']}): {r['note']}")
    return out


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--pred", required=True)
    m.add_argument("--rows", default=os.path.join(ROOT, "eval", "test_rows.jsonl"))
    m.add_argument("--n", type=int, default=40)
    m.add_argument("--seed", type=int, default=31)
    m.add_argument("--out", default=OUT)
    s = sub.add_parser("score")
    s.add_argument("--sheet", required=True)
    a = ap.parse_args()
    if a.cmd == "make":
        make(a.pred, a.rows, a.n, a.seed, a.out)
    else:
        score(a.sheet)


if __name__ == "__main__":
    main()
