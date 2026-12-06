"""Measure the checkers themselves: false-fail rate on good lines, catch rate on broken lines.

Good lines: the 192 native-reviewed gold rows (data/gold: 120 explanations + 72 refusal/answer rows).
Broken lines: the same rows with one error injected by code (scripts/inject_errors.py), one type each.

Held-out design (frozen):
  * gold medicines are split 50/50 by a seeded shuffle (SPLIT_SEED): dev medicines / held-out medicines;
  * the injected text pools (advice, English sentences, verdicts, paraphrased refusals and closings; written by a
    separate step that never saw the checker code) are split in half by POOL_SEED: dev pools / held-out pools;
  * checkers are tuned on dev only; the held-out split runs once at the end (each held-out run is appended to
    notes/phase3/heldout_runs.log with the checkers' sha256, so repeated runs are visible).
"caught" = the metric that should catch that error type fails (EXPECTED_METRIC), not just any metric.

  python -I scripts/checker_accuracy.py --split dev [-v]
  python -I scripts/checker_accuracy.py --split heldout --write      # once, at the end -> eval/checker_accuracy.md
"""
import argparse
import hashlib
import json
import os
import random
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checkers import check, load_sections  # noqa: E402
from common import DATA, ROOT, read_jsonl  # noqa: E402
from inject_errors import ERROR_TYPES, EXPECTED_METRIC, inject, split_pools  # noqa: E402

SPLIT_SEED = 20261206
POOL_SEED = 1206
POOLS = os.path.join(ROOT, "eval", "src", "inject_pools.json")
RESULTS = os.path.join(ROOT, "eval", "results", "checker_accuracy.json")


def gold_rows():
    rows = []
    for name in ("gold_explanations.jsonl", "refusals.jsonl"):
        for r in read_jsonl(os.path.join(DATA, "gold", name)):
            r.setdefault("kind", "explain")
            rows.append(r)
    return rows


def split_medicines(rows, secs):
    meds = sorted({secs[r["chunk_id"]]["medicine_id"] for r in rows})
    random.Random(SPLIT_SEED).shuffle(meds)
    half = len(meds) // 2
    return set(meds[:half]), set(meds[half:])


def evaluate(split, verbose=False):
    secs = load_sections()
    rows = gold_rows()
    dev_meds, held_meds = split_medicines(rows, secs)
    meds = dev_meds if split == "dev" else held_meds
    rows = [r for r in rows if secs[r["chunk_id"]]["medicine_id"] in meds]
    pools_dev, pools_held = split_pools(json.load(open(POOLS, encoding="utf-8")), POOL_SEED)
    pools = pools_dev if split == "dev" else pools_held

    good_fail, good_fail_rows = 0, []
    per_metric_ff = defaultdict(int)
    for r in rows:
        res = check(r, secs[r["chunk_id"]], r["completion"])
        if not res["pass"]:
            good_fail += 1
            good_fail_rows.append((r["id"], [f"{m}: {x}" for m, v in res["metrics"].items() for x in v["reasons"]]))
        for m, v in res["metrics"].items():
            if v["pass"] is False:
                per_metric_ff[m] += 1
    by_type = {}
    misses = defaultdict(list)
    for et in ERROR_TYPES:
        n = caught = caught_any = 0
        for r in rows:
            rng = random.Random(f"{SPLIT_SEED}|{split}|{r['id']}|{et}")
            broken = inject(r, secs[r["chunk_id"]], et, pools, rng)
            if broken is None or broken == r["completion"]:
                continue
            res = check(r, secs[r["chunk_id"]], broken)
            n += 1
            ok = res["metrics"][EXPECTED_METRIC[et]]["pass"] is False
            caught += ok
            caught_any += not res["pass"]
            if not ok:
                misses[et].append((r["id"], broken))
        by_type[et] = {"n": n, "caught": caught, "caught_any_metric": caught_any,
                       "catch_rate": round(100 * caught / n, 1) if n else None}
    n_b = sum(v["n"] for v in by_type.values())
    c_b = sum(v["caught"] for v in by_type.values())
    out = {"split": split, "medicines": sorted(meds), "n_good": len(rows), "good_false_fail": good_fail,
           "false_fail_rate": round(100 * good_fail / len(rows), 1) if rows else None,
           "false_fail_by_metric": dict(per_metric_ff), "good_fail_rows": good_fail_rows,
           "n_broken": n_b, "caught": c_b, "catch_rate": round(100 * c_b / n_b, 1) if n_b else None,
           "by_type": by_type}
    if verbose:
        for rid, rs in good_fail_rows:
            print(f"GOOD FAIL {rid}: {'; '.join(rs)}")
        for et, ms in misses.items():
            for rid, b in ms[:4]:
                print(f"MISS {et} {rid}: {b[:300]!r}")
    return out


def checkers_sha():
    with open(os.path.join(ROOT, "scripts", "checkers.py"), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def table(res):
    L = ["| Error type | Caught by metric | Dev | Held-out |", "|---|---|---|---|"]
    for et in ERROR_TYPES:
        cells = []
        for sp in ("dev", "heldout"):
            v = res.get(sp, {}).get("by_type", {}).get(et)
            cells.append("–" if not v or not v["n"] else f"{v['catch_rate']:.1f}% ({v['caught']}/{v['n']})")
        L.append(f"| {et} | {EXPECTED_METRIC[et]} | " + " | ".join(cells) + " |")
    tot = [f"{res[sp]['catch_rate']:.1f}% ({res[sp]['caught']}/{res[sp]['n_broken']})" if sp in res else "–"
           for sp in ("dev", "heldout")]
    ff = [f"{res[sp]['false_fail_rate']:.1f}% ({res[sp]['good_false_fail']}/{res[sp]['n_good']})" if sp in res
          else "–" for sp in ("dev", "heldout")]
    L.append("| **All broken lines** | | " + " | ".join(tot) + " |")
    L.append("| **False-fail rate on good (gold) lines** | | " + " | ".join(ff) + " |")
    return "\n".join(L)


MD_HEAD = """# Checker accuracy (Phase 3)

How accurate are the rule checkers (`scripts/checkers.py`) themselves? Built by `scripts/checker_accuracy.py`.

* **Good lines:** the 192 native-reviewed gold rows (`data/gold`: 120 explanations + 54 refusal + 18 answer rows,
  19 seed medicines). Every one should pass; a fail is a false fail.
* **Broken lines:** the same rows with one error injected by code (`scripts/inject_errors.py`), 13 error types.
  "Caught" = the metric meant to catch that error fails (not just any metric).
* **Dev / held-out:** gold medicines split 50/50 by a seeded shuffle; the text pools used for injected sentences
  (advice, English sentences, verdicts, paraphrased refusals and closings, `eval/src/inject_pools.json`, written
  without access to the checker code) are split in half by seed too, so held-out errors use wording the checkers were
  never tuned on. Checkers were tuned on dev only. **The held-out number is the one we report.**
* **Caveat on the false-fail number:** the first, untuned checker pass was run on all 192 gold rows before the split
  was fixed (150/192 passed; the fails were checker bugs: unit boundaries, abbreviation plurals, doctor-credited dose
  changes, label words in Latin), and two later pattern changes were checked against all gold rows too. So the
  held-out *false-fail* rate is not blind. The held-out *catch* rates are: the held-out text pools were never viewed
  during tuning.
* Held-out medicines: {held}
* Checkers sha256 at the held-out run: `{sha}` ({date}). Held-out runs are logged in `notes/phase3/heldout_runs.log`.

## Results

{table}

{ff_note}

**Reading the held-out numbers:** numbers, units, digits, script, form and the closing line hold up on unseen
wording. The three word-pattern types (`added_advice`, `refusal_answers`, `answer_refuses`) drop sharply from dev to
held-out: the patterns were fitted to the dev wording. So a pass on "no advice" or "refusal correct" is weaker
evidence than a pass on the other metrics; a fail is still reliable (0 false fails). This held-out number is frozen;
the checkers were not changed after it.

## Limits (what the checkers cannot see)
* **Advice, verdicts and paraphrased refusals are matched by word patterns.** A new way of phrasing advice in
  Kannada or Hindi can slip through (see the held-out catch rate for `added_advice` / `refusal_answers` /
  `answer_refuses`). Sentences that credit the doctor ("your doctor may raise the dose") or say "I can't say whether"
  are allowed, so advice wrapped in such a sentence is missed.
* **Serious-warning coverage checks that each risk is *named*** (concept lexicon in code: death, bleeding, allergy,
  pregnancy/unborn baby, liver, kidney, suicide, breathing, coma, seizures, addiction/misuse, overdose, blood cells,
  heart, stroke, skin, infection, alcohol, MAOI, low blood sugar, newborn withdrawal, "must not use"), not that the
  sentence about it is correct ("may cause death" vs "does not cause death" both pass). Risks outside the lexicon are
  not checked. `dropped_serious` injection uses the same lexicon to find the sentences to drop, so its catch rate is
  an upper bound.
* **Facts:** numbers and units are checked; the meaning around them is not (a number moved to the wrong sentence
  passes). Number words are matched as whole words, so Kannada number words with case endings are not read.
* **Script:** Latin words that are also label words are allowed in runs of at most 2 (drug-class names such as
  "ACE inhibitor"); a short English phrase made of label words can pass.
* Gold rows are short, clean and in-style; real model outputs fail in messier ways. The real-output review
  (`notes/review/checker_real.csv`, 40 baseline outputs marked agree/disagree by the native reviewer) checks
  that. Result: the reviewer agreed with all 40 verdicts (en 14/14, kn 13/13, hi 13/13; checker pass 17/17, fail
  23/23). The sample has few advice-style outputs, so it does not test the weak advice patterns much.
"""


def write_md(all_res):
    held = all_res.get("heldout", {})
    ff = []
    for sp in ("dev", "heldout"):
        if sp in all_res and all_res[sp]["good_fail_rows"]:
            ff.append(f"False fails ({sp}): " + "; ".join(f"`{rid}` ({', '.join(rs)})"
                                                         for rid, rs in all_res[sp]["good_fail_rows"]))
    md = MD_HEAD.format(held=", ".join(held.get("medicines", [])) or "–", sha=held.get("checkers_sha256", "–"),
                        date=held.get("date", "–"), table=table(all_res),
                        ff_note="\n".join(ff) or "No gold row fails any metric in either split.")
    with open(os.path.join(ROOT, "eval", "checker_accuracy.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(md)


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("dev", "heldout"), required=True)
    ap.add_argument("--write", action="store_true", help="store this split's result in eval/results/checker_accuracy.json")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    res = evaluate(a.split, a.verbose)
    sha = checkers_sha()
    res["checkers_sha256"] = sha
    res["date"] = time.strftime("%Y-%m-%d %H:%M")
    if a.split == "heldout":
        log = os.path.join(ROOT, "notes", "phase3", "heldout_runs.log")
        os.makedirs(os.path.dirname(log), exist_ok=True)
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{res['date']} checkers_sha256={sha} catch={res['catch_rate']} ff={res['false_fail_rate']}\n")
    all_res = {}
    if os.path.exists(RESULTS):
        all_res = json.load(open(RESULTS, encoding="utf-8"))
    if a.write:
        all_res[a.split] = res
        os.makedirs(os.path.dirname(RESULTS), exist_ok=True)
        with open(RESULTS, "w", encoding="utf-8", newline="\n") as f:
            json.dump(all_res, f, indent=1, ensure_ascii=False)
    show = dict(all_res)
    show[a.split] = res
    print(table(show))
    if a.write:
        write_md(all_res)


if __name__ == "__main__":
    main()
