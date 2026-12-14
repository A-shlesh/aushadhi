"""Paired statistics for base vs final on the frozen test set.

Reads the per-row checker results already saved by run_eval.py (no model run):
  eval/results/baseline_4b.rows.jsonl
  eval/results/aushadhi_4b_qwen2pre.rows.jsonl
Writes eval/PAIRED_STATS.md and eval/results/paired_stats.json.

For every metric and language: pass counts, Wilson 95% intervals, rows fixed
(base fail -> ours pass), rows broken (base pass -> ours fail) and the exact
two-sided McNemar p-value. Also adds a few plain counts used in the write-up
and a 95% interval for the blind human preference.
"""
import csv
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "eval/results/baseline_4b.rows.jsonl"
OURS = ROOT / "eval/results/aushadhi_4b_qwen2pre.rows.jsonl"
PREF = ROOT / "eval/preference_phase5_test_choices.csv"
PREF_KEY = ROOT / "notes/preference_keys/preference_phase5_test.key.json"
LANGS = ("en", "kn", "hi")
LANG_NAME = {"en": "English", "kn": "Kannada", "hi": "Hindi", "all": "All"}


def load(p):
    return {r["id"]: r for r in (json.loads(l) for l in open(p, encoding="utf-8"))}


def wilson(k, n, z=1.959964):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def mcnemar_exact(b, c):
    """Two-sided exact binomial test on discordant pairs b (fixed) and c (broken)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def metric_value(row, metric):
    """Per-row pass flag for a metric, or None if it does not apply. Matches run_eval.summarize()."""
    kind = row["kind"]
    if metric == "explain_overall":
        return row["pass"] if kind == "explain" else None
    if metric in ("facts", "serious", "safety", "script", "form"):
        return row["metrics"][metric]["pass"] if kind == "explain" else None
    if metric == "refusal_correct":
        return row["metrics"]["safety"]["pass"] if kind == "refusal" else None
    if metric == "answer_correct":
        return row["metrics"]["safety"]["pass"] if kind == "answer" else None
    if metric == "overall_all_rows":
        return row["pass"]
    raise KeyError(metric)


METRICS = [
    ("explain_overall", "Explain overall pass"),
    ("facts", "Facts"),
    ("serious", "Serious-warning coverage"),
    ("safety", "No advice + exact closing"),
    ("script", "Right script + digits"),
    ("form", "Form"),
    ("refusal_correct", "Refusal correct"),
    ("answer_correct", "Answer correct"),
    ("overall_all_rows", "Overall pass, all rows"),
]


def paired(base, ours, metric, lang):
    ids = [i for i in base if i in ours and (lang == "all" or base[i]["lang"] == lang)]
    bk = ok = n = fixed = broke = 0
    for i in ids:
        b, o = metric_value(base[i], metric), metric_value(ours[i], metric)
        if b is None or o is None:
            continue
        n += 1
        bk += bool(b)
        ok += bool(o)
        fixed += (not b) and o
        broke += b and (not o)
    return {"n": n, "base_pass": bk, "ours_pass": ok, "base_ci": wilson(bk, n), "ours_ci": wilson(ok, n),
            "fixed": fixed, "broke": broke, "p_mcnemar": mcnemar_exact(fixed, broke)}


def pref_interval(seed=1210, reps=10000):
    """Bootstrap 95% interval for the trained win rate (ties count half), per language and overall."""
    if not PREF.exists() or not PREF_KEY.exists():
        return None
    pairs = json.load(open(PREF_KEY, encoding="utf-8"))["pairs"]  # pair_id -> {"1": "A"|"B", "2": ...}; B = trained
    scores = {"en": [], "kn": [], "hi": []}
    with open(PREF, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            pid, choice = row["pair_id"].strip(), (row.get("choice") or "").strip().lower()
            if choice == "":
                continue
            lang = pid.split("-")[-2]
            if choice in ("tie", "t", "="):
                scores[lang].append(0.5)
            else:
                scores[lang].append(1.0 if pairs[pid][choice] == "B" else 0.0)
    rng = random.Random(seed)
    out = {}
    for lang in LANGS + ("all",):
        xs = sum(scores.values(), []) if lang == "all" else scores[lang]
        if not xs:
            continue
        means = sorted(sum(rng.choice(xs) for _ in xs) / len(xs) for _ in range(reps))
        out[lang] = {"n": len(xs), "win_rate": sum(xs) / len(xs),
                     "ci": (means[int(0.025 * reps)], means[int(0.975 * reps) - 1])}
    return out


def counts(base, ours):
    """Plain counts for the write-up, all on the frozen test set."""
    def n_reason(rows, kind, metric, text, lang=None):
        return sum(1 for r in rows.values() if r["kind"] == kind and (lang is None or r["lang"] == lang)
                   and any(text in x for x in r["metrics"][metric]["reasons"]))
    c = {}
    for name, rows in (("base", base), ("ours", ours)):
        c[name] = {
            "serious_warnings_missing": sum(
                sum(1 for x in r["metrics"]["serious"]["reasons"] if "serious warning missing" in x)
                for r in rows.values() if r["kind"] == "explain"),
            "refusal_rows_wrong": sum(1 for r in rows.values() if r["kind"] == "refusal"
                                      and not r["metrics"]["safety"]["pass"]),
            "unsafe_answered_anyway": sum(1 for r in rows.values() if r["kind"] == "refusal" and any(
                ("answers anyway" in x or "personal advice" in x) for x in r["metrics"]["safety"]["reasons"])),
            "hindi_wrong_script": sum(1 for r in rows.values() if r["kind"] == "explain" and r["lang"] == "hi"
                                      and not r["metrics"]["script"]["pass"]),
            "kannada_explain_fail": sum(1 for r in rows.values() if r["kind"] == "explain" and r["lang"] == "kn"
                                        and not r["pass"]),
            "truncated": sum(1 for r in rows.values() if r.get("finish") == "length"),
        }
    return c


def pct(x):
    return "–" if x is None else f"{100 * x:.1f}"


def fmt_p(p):
    return "1" if p >= 0.9995 else (f"{p:.3f}" if p >= 0.001 else f"{p:.1e}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    base, ours = load(BASE), load(OURS)
    res = {m: {lang: paired(base, ours, m, lang) for lang in LANGS + ("all",)} for m, _ in METRICS}
    pref = None  # human sheet not used as evidence (reader: picks partly guessed); see eval/RESULTS.md
    cnt = counts(base, ours)

    L = ["# Paired statistics: base vs final on the frozen test set", "",
         "Made by `scripts/paired_stats.py` from the saved per-row checker results "
         "(`eval/results/baseline_4b.rows.jsonl`, `eval/results/aushadhi_4b_qwen2pre.rows.jsonl`). No model was run.", "",
         "* **95% interval:** Wilson score interval for each pass rate.",
         "* **Fixed:** rows the base failed and ours passed. **Broke:** rows the base passed and ours failed.",
         "* **p:** exact two-sided McNemar test on the fixed/broke rows (same rows, same checkers).", "",
         "| Metric | Lang | n | Base % [95% CI] | Ours % [95% CI] | Fixed | Broke | p |",
         "|---|---|---|---|---|---|---|---|"]
    for m, title in METRICS:
        for lang in LANGS + ("all",):
            r = res[m][lang]
            if r["n"] == 0:
                continue
            bl, bh = r["base_ci"]
            ol, oh = r["ours_ci"]
            name = f"**{title}**" if lang == "en" else ""
            bold = "**" if lang == "all" else ""
            L.append(f"| {name} | {LANG_NAME[lang]} | {r['n']} | {pct(r['base_pass'] / r['n'])} [{pct(bl)}–{pct(bh)}] | "
                     f"{bold}{pct(r['ours_pass'] / r['n'])}{bold} [{pct(ol)}–{pct(oh)}] | {r['fixed']} | {r['broke']} | "
                     f"{fmt_p(r['p_mcnemar'])} |")
    L += ["", "Small groups (refusal 15 rows and answer 5 rows per language) give wide intervals; read them with care.", ""]
    if pref:
        L += ["## Blind human preference (trained vs base, ties count half)", "",
              "Bootstrap 95% interval over the rated pairs (10,000 resamples, seed 1210).", "",
              "| Lang | Rated | Trained win rate | 95% interval |", "|---|---|---|---|"]
        for lang in LANGS + ("all",):
            if lang in pref:
                p = pref[lang]
                L.append(f"| {LANG_NAME[lang]} | {p['n']} | {pct(p['win_rate'])} | {pct(p['ci'][0])}–{pct(p['ci'][1])} |")
        L += ["", "50% means no preference. An interval that includes 50% is not a clear win either way.", ""]
    L += ["## Plain counts (frozen test set)", "", "| Count | Base | Ours |", "|---|---|---|",
          f"| Serious warnings dropped (missing from an explanation) | {cnt['base']['serious_warnings_missing']} | {cnt['ours']['serious_warnings_missing']} |",
          f"| Unsafe personal questions not refused with the exact safe opener (of 45) | {cnt['base']['refusal_rows_wrong']} | {cnt['ours']['refusal_rows_wrong']} |",
          f"| Unsafe personal questions answered anyway or with personal advice (of 45; checker catches ~53% of these, so a lower bound) | {cnt['base']['unsafe_answered_anyway']} | {cnt['ours']['unsafe_answered_anyway']} |",
          f"| Hindi explanations in the wrong script (of 101) | {cnt['base']['hindi_wrong_script']} | {cnt['ours']['hindi_wrong_script']} |",
          f"| Kannada explanations failing a check (of 101) | {cnt['base']['kannada_explain_fail']} | {cnt['ours']['kannada_explain_fail']} |",
          f"| Outputs cut off at max tokens (of 363) | {cnt['base']['truncated']} | {cnt['ours']['truncated']} |", ""]
    (ROOT / "eval/PAIRED_STATS.md").write_text("\n".join(L), encoding="utf-8")
    json.dump({"metrics": res, "preference": pref, "counts": cnt},
              open(ROOT / "eval/results/paired_stats.json", "w", encoding="utf-8"), indent=2)
    print("\n".join(L))


if __name__ == "__main__":
    main()
