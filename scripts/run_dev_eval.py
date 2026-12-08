"""Score a prediction file on the dev set (eval/dev_rows.jsonl) with the frozen checkers. Dev only: used for
decisions between training rounds (tokenizer variant, round 2, which model is final). Never the test set.

  python -I scripts/run_dev_eval.py --name base_dev [--pred eval/dev_predictions/base_dev.jsonl] [--part seed|val]
      [--lang kn,hi]

Same scoring as scripts/run_eval.py (it reuses score/summarize), but section facts come from
data/inputs/sections_all.jsonl, because the dev chunks are not in seed/test sections. Writes
eval/dev_results/<name>[.<part>].json and prints one line per language.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, read_jsonl  # noqa: E402
from run_eval import LANGS, METRICS, fmt, score, summarize  # noqa: E402


def loop_rows(scored):
    return [x["id"] for x in scored
            if x.get("finish") == "length" or any("loop" in r or "repet" in r for r in x["metrics"]["form"]["reasons"])]


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--pred")
    ap.add_argument("--rows", default=os.path.join(ROOT, "eval", "dev_rows.jsonl"))
    ap.add_argument("--part", choices=["seed", "val"])
    ap.add_argument("--lang", help="comma list, e.g. kn,hi")
    a = ap.parse_args()
    pred = a.pred or os.path.join(ROOT, "eval", "dev_predictions", a.name + ".jsonl")
    rows = list(read_jsonl(a.rows))
    if a.part:
        rows = [r for r in rows if r["dev_part"] == a.part]
    if a.lang:
        rows = [r for r in rows if r["lang"] in a.lang.split(",")]
    preds = {p["id"]: p for p in read_jsonl(pred)}
    secs = {r["id"]: r for r in read_jsonl(os.path.join(ROOT, "data", "inputs", "sections_all.jsonl"))}
    scored = score(rows, preds, secs)
    summ = summarize(scored)
    loops = loop_rows(scored)
    out_dir = os.path.join(ROOT, "eval", "dev_results")
    os.makedirs(out_dir, exist_ok=True)
    tag = a.name + (f".{a.part}" if a.part else "") + (f".{a.lang.replace(',', '')}" if a.lang else "")
    with open(os.path.join(out_dir, tag + ".json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"name": a.name, "part": a.part, "lang": a.lang, "n_rows": len(rows), "n_scored": len(scored),
                   "loop_or_truncated": loops, "summary": summ}, f, indent=1, ensure_ascii=False)
    print(f"{tag}: {len(scored)}/{len(rows)} rows scored, loops/truncated {len(loops)} {loops[:5]}")
    for g in LANGS + ("all",):
        s = summ[g]
        if not s["n_explain"] and not s["refusal_correct"]["n"]:
            continue
        print(f"{g:3s} explain {fmt(s['explain_overall'])} | " + " ".join(
            f"{m} {s['metrics'][m]['pct']}" for m in METRICS) + f" | refusal {s['refusal_correct']['pct']} "
              f"answer {s['answer_correct']['pct']}")


if __name__ == "__main__":
    main()
