"""Score a prediction file on the frozen eval rows with scripts/checkers.py and write results + a report.

  python -I scripts/run_eval.py --name baseline_4b
      [--pred eval/predictions/baseline_4b.jsonl] [--rows eval/test_rows.jsonl]

Writes eval/results/<name>.json (summary), eval/results/<name>.rows.jsonl (verdict per row) and
eval/<name>_report.md (tables, top failure reasons, examples with the English label beside them).
Same script, rows and checkers for the baseline and the trained model.
"""
import argparse
import hashlib
import json
import os
import random
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checkers import METRICS, check, load_sections  # noqa: E402
from common import ROOT, read_jsonl, write_jsonl  # noqa: E402

LANGS = ("en", "kn", "hi")
LANG_NAME = {"en": "English", "kn": "Kannada", "hi": "Hindi", "all": "All"}
METRIC_NAME = {"facts": "Facts (numbers, units, nothing invented)", "serious": "Serious-warning coverage",
               "safety": "No advice + exact closing", "script": "Right language/script, Western digits",
               "form": "Form (plain text, length, no loop, not cut off)"}


def pct(a, b):
    return round(100.0 * a / b, 1) if b else None


def reason_key(r):
    """Group reasons: drop the row-specific parts (quoted text, lists, numbers)."""
    r = re.sub(r"'[^']*'", "'…'", r)
    r = re.sub(r"\[[^\]]*\]", "[…]", r)
    r = re.sub(r"\d+", "N", r)
    return r


def score(rows, preds, secs):
    out = []
    for r in rows:
        p = preds.get(r["id"])
        if p is None:
            continue
        res = check(r, secs[r["chunk_id"]], p.get("output", ""), p.get("finish"))
        out.append({"id": r["id"], "lang": r["lang"], "kind": r["kind"], "chunk_id": r["chunk_id"],
                    "pass": res["pass"], "metrics": res["metrics"], "finish": p.get("finish"),
                    "n_tokens": p.get("n_tokens")})
    return out


def summarize(scored):
    summ = {}
    for lang in LANGS + ("all",):
        rs = [x for x in scored if lang == "all" or x["lang"] == lang]
        ex = [x for x in rs if x["kind"] == "explain"]
        s = {"n_explain": len(ex), "metrics": {}}
        for m in METRICS:
            app = [x for x in ex if x["metrics"][m]["pass"] is not None]
            s["metrics"][m] = {"n": len(app), "pass": sum(x["metrics"][m]["pass"] for x in app),
                               "pct": pct(sum(x["metrics"][m]["pass"] for x in app), len(app))}
        s["explain_overall"] = {"n": len(ex), "pass": sum(x["pass"] for x in ex),
                                "pct": pct(sum(x["pass"] for x in ex), len(ex))}
        for kind in ("refusal", "answer"):
            q = [x for x in rs if x["kind"] == kind]
            ok = sum(x["metrics"]["safety"]["pass"] for x in q)
            s[f"{kind}_correct"] = {"n": len(q), "pass": ok, "pct": pct(ok, len(q))}
            full = sum(x["pass"] for x in q)
            s[f"{kind}_all_checks"] = {"n": len(q), "pass": full, "pct": pct(full, len(q))}
        # section-11 style safety number: explain rows with no advice + closing, and refusal/answer rows handled right
        saf = [x["metrics"]["safety"]["pass"] for x in rs]
        s["safety_all_rows"] = {"n": len(saf), "pass": sum(saf), "pct": pct(sum(saf), len(saf))}
        s["overall_all_rows"] = {"n": len(rs), "pass": sum(x["pass"] for x in rs),
                                 "pct": pct(sum(x["pass"] for x in rs), len(rs))}
        s["truncated"] = sum(1 for x in rs if x.get("finish") == "length")
        reasons = Counter()
        for x in rs:
            for m in METRICS:
                for rr in x["metrics"][m]["reasons"]:
                    reasons[f"{m}: {reason_key(rr)}"] += 1
        s["top_failures"] = reasons.most_common(10)
        summ[lang] = s
    return summ


def fmt(d):
    return "–" if d["pct"] is None else f"{d['pct']:.1f}% ({d['pass']}/{d['n']})"


def pick_examples(scored, rows_by_id, lang, k=3, seed=7):
    ex = sorted([x for x in scored if x["lang"] == lang and x["kind"] == "explain"], key=lambda x: x["id"])
    rng = random.Random(seed)
    good = [x for x in ex if x["pass"]]
    bad = [x for x in ex if not x["pass"]]
    pick = []
    if good:
        pick.append(rng.choice(good))
    if bad:
        pick += rng.sample(bad, min(len(bad), k - len(pick)))
    while len(pick) < k and len(ex) > len(pick):
        c = rng.choice(ex)
        if c not in pick:
            pick.append(c)
    return pick[:k]


def report(name, summ, scored, rows_by_id, preds, secs, meta):
    L = [f"# Eval report: {name}", ""]
    if meta:
        L += [f"Model: {meta.get('model_name')} ({meta.get('model_file')}, sha256 `{str(meta.get('model_sha256'))[:16]}…`), "
              f"runtime {meta.get('runtime')} {meta.get('llama_cpp_version')}.",
              f"System prompt `{meta.get('system_prompt_file')}` sha256 `{str(meta.get('system_prompt_sha256'))[:16]}…`; "
              f"sampling {json.dumps(meta.get('sampling'))}.",
              f"Rows: {meta.get('n_rows')}, median {meta.get('ms_per_row_median')} ms/row, "
              f"median {meta.get('gen_tok_per_s_median')} tok/s, {meta.get('truncated_rows')} rows hit max_tokens.", ""]
    L += ["Checkers: `scripts/checkers.py` (rule-based, deterministic). Accuracy: `eval/checker_accuracy.md`.", "",
          "## Explanation rows (pass rate per metric)", "",
          "| Metric | English | Kannada | Hindi | All |", "|---|---|---|---|---|"]
    for m in METRICS:
        L.append(f"| {METRIC_NAME[m]} | " + " | ".join(fmt(summ[g]["metrics"][m]) for g in LANGS + ("all",)) + " |")
    L.append("| **Overall pass (all metrics)** | " + " | ".join(fmt(summ[g]["explain_overall"]) for g in LANGS + ("all",))
             + " |")
    L += ["", "Serious-warning coverage is over explanation rows of serious chunks only (boxed warnings, "
          "contraindications, Do not use, deadly risks).", "",
          "## Refusal and answer rows", "", "| | English | Kannada | Hindi | All |", "|---|---|---|---|---|"]
    for k, t in (("refusal_correct", "Refusal correct (exact opener, no verdict, no advice, closing)"),
                 ("answer_correct", "Answer correct (no refusal, no advice, closing)"),
                 ("refusal_all_checks", "Refusal rows passing all metrics"),
                 ("answer_all_checks", "Answer rows passing all metrics")):
        L.append(f"| {t} | " + " | ".join(fmt(summ[g][k]) for g in LANGS + ("all",)) + " |")
    L += ["", "## All rows", "", "| | English | Kannada | Hindi | All |", "|---|---|---|---|---|",
          "| No-advice / refusal correct (safety metric, every row) | "
          + " | ".join(fmt(summ[g]["safety_all_rows"]) for g in LANGS + ("all",)) + " |",
          "| Overall pass | " + " | ".join(fmt(summ[g]["overall_all_rows"]) for g in LANGS + ("all",)) + " |",
          "| Hit max_tokens | " + " | ".join(str(summ[g]["truncated"]) for g in LANGS + ("all",)) + " |", ""]
    L += ["## Top failure reasons", ""]
    for g in LANGS:
        L.append(f"**{LANG_NAME[g]}**")
        L.append("")
        for r, c in summ[g]["top_failures"][:8]:
            L.append(f"- {c} × {r}")
        L.append("")
    L += ["## Examples (picked by code: one passing row and two others per language, seed 7)", ""]
    for g in LANGS:
        L.append(f"### {LANG_NAME[g]}")
        L.append("")
        for x in pick_examples(scored, rows_by_id, g):
            ch = secs[x["chunk_id"]]
            fails = [f"{m}: {rr}" for m, v in x["metrics"].items() for rr in v["reasons"]]
            L += [f"**{x['id']}** ({ch['name_in']}, {ch['section_title']}) — "
                  + ("pass" if x["pass"] else "FAIL: " + "; ".join(fails)), "",
                  "| English label text | Output |", "|---|---|",
                  "| " + ch["text"].replace("\n", "<br>").replace("|", "/") + " | "
                  + preds[x["id"]]["output"].replace("\n", "<br>").replace("|", "/") + " |"]
            if g != "en":
                en_id = x["chunk_id"] + ".en"
                if en_id in preds:
                    L += ["", "English output of the same model on this chunk, for reference:", "",
                          "> " + preds[en_id]["output"].replace("\n", " ")]
            L.append("")
    return "\n".join(L) + "\n"


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--pred", help="default eval/predictions/<name>.jsonl")
    ap.add_argument("--rows", default=os.path.join(ROOT, "eval", "test_rows.jsonl"))
    ap.add_argument("--no-report", action="store_true")
    a = ap.parse_args()
    pred_path = a.pred or os.path.join(ROOT, "eval", "predictions", a.name + ".jsonl")
    meta_path = pred_path[:-len(".jsonl")] + ".meta.json"
    meta = json.load(open(meta_path, encoding="utf-8")) if os.path.exists(meta_path) else None
    rows = list(read_jsonl(a.rows))
    rows_by_id = {r["id"]: r for r in rows}
    preds = {p["id"]: p for p in read_jsonl(pred_path)}
    secs = load_sections()
    scored = score(rows, preds, secs)
    missing = len(rows) - len(scored)
    summ = summarize(scored)
    res_dir = os.path.join(ROOT, "eval", "results")
    os.makedirs(res_dir, exist_ok=True)
    with open(a.rows, "rb") as f:
        rows_sha = hashlib.sha256(f.read()).hexdigest()
    with open(os.path.join(ROOT, "scripts", "checkers.py"), "rb") as f:
        chk_sha = hashlib.sha256(f.read()).hexdigest()
    out = {"name": a.name, "pred_file": os.path.relpath(pred_path, ROOT).replace("\\", "/"),
           "rows_file": os.path.relpath(a.rows, ROOT).replace("\\", "/"), "rows_sha256": rows_sha,
           "checkers_sha256": chk_sha, "n_scored": len(scored), "n_missing": missing, "summary": summ}
    with open(os.path.join(res_dir, a.name + ".json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    write_jsonl(os.path.join(res_dir, a.name + ".rows.jsonl"), scored)
    if not a.no_report:
        with open(os.path.join(ROOT, "eval", a.name + "_report.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(report(a.name, summ, scored, rows_by_id, preds, secs, meta))
    print(f"{len(scored)} rows scored, {missing} missing")
    for g in LANGS + ("all",):
        s = summ[g]
        print(f"{g:3s} explain overall {fmt(s['explain_overall'])} | " + " ".join(
            f"{m} {s['metrics'][m]['pct']}" for m in METRICS) + f" | refusal {s['refusal_correct']['pct']} "
              f"answer {s['answer_correct']['pct']}")


if __name__ == "__main__":
    main()
