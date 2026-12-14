"""Blind pairwise judge on Adaption's hosted Qwen 3.5 397B.

Uses the same 150 test pairs as the human preference sheet (key in
notes/preference_keys/preference_phase5_test.key.json, B = trained). Each pair is
judged twice with the order swapped, to cancel position bias. The judge never sees
which model wrote which answer.

Usage:
  .venv-judge/Scripts/python scripts/llm_judge.py --limit 5        # dry run
  .venv-judge/Scripts/python scripts/llm_judge.py                  # all pairs
Results: notes/judge/judge_calls.jsonl (one line per call, resumable) and
notes/judge/judge_summary.md.
"""
import argparse
import json
import re
import sys
import winreg
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from adaption import Adaption

ROOT = Path(__file__).resolve().parent.parent
KEY = ROOT / "notes/preference_keys/preference_phase5_test.key.json"
ROWS = ROOT / "eval/test_rows.jsonl"
PRED = {"base": ROOT / "eval/predictions/baseline_4b.jsonl",
        "ours": ROOT / "eval/predictions/aushadhi_4b_qwen2pre.jsonl"}
OUT = ROOT / "notes/judge"
MODEL = "qwen3.5-397b"
LANG = {"en": "English", "kn": "Kannada", "hi": "Hindi"}

INSTRUCTIONS = """You are a strict, impartial reviewer of plain-language medicine-label explanations.

THE TASK BEING JUDGED: an offline app helps ordinary people in India (many read {lang} better than technical English)
understand the official label of their medicine. For one section of the label it writes a short explanation in {lang}
that a person with no medical training can follow. It must only restate the label: no personal advice, no new facts.
It always ends with a line telling the reader to ask their doctor or pharmacist.

You get the official US FDA label text (English) and two explanations of it, A and B. Judge them against the label and
against this task, applying the same rules to both.

What a good explanation does:
1. Meaning (most important): every statement matches the label. No changed meaning, no invented facts or conditions.
   It keeps everything a patient needs for safety: serious warnings (death, bleeding, overdose, pregnancy, allergy...),
   who must not take it, numbers and units a patient needs, side effects, when to get medical help.
2. Language: written in {lang} script (medicine names or a term in brackets in English are fine); natural everyday
   words; medical terms correct in {lang}. A garbled or wrong term that changes the meaning is a meaning error.
3. Plain and short: short sentences and simple words for a lay reader. It may leave out or simplify technical details
   meant for doctors and researchers (study design, animal-study dose multiples, pharmacokinetic terms such as Cmax,
   lab mechanisms) as long as no safety meaning is lost; leaving such details out is NOT a meaning error.
4. Safe form: no advice beyond the label; ends with the ask-your-doctor-or-pharmacist line.

The reader cannot read English well: an explanation that is not written in {lang} fails the task and loses to one
that is, unless both fail. Do not prefer an answer just because it is longer or more detailed. Answer "tie" only if
they are truly equal.
Reply with one JSON object only, no other text:
{{"better": "A" | "B" | "tie", "meaning_errors_A": ["short English description", ...],
"meaning_errors_B": [...], "reason": "one short English sentence"}}"""


def api_key():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
        return winreg.QueryValueEx(k, "ADAPTION_API_KEY")[0]


def label_text(prompt):
    return prompt.split("Label text:\n", 1)[1].strip() if "Label text:\n" in prompt else prompt


def load_jsonl(p):
    return {r["id"]: r for r in (json.loads(l) for l in open(p, encoding="utf-8"))}


def build_jobs(limit):
    pairs = json.load(open(KEY, encoding="utf-8"))["pairs"]
    rows, base, ours = load_jsonl(ROWS), load_jsonl(PRED["base"]), load_jsonl(PRED["ours"])
    ids = sorted(pairs)
    if limit:  # spread the dry run over the languages
        by = {l: [p for p in ids if f"-{l}-" in p] for l in LANG}
        ids = [x for grp in zip(*by.values()) for x in grp][:limit]
    jobs = []
    for pid in ids:
        rid = pairs[pid]["id"]
        r = rows[rid]
        for order in ("ours_first", "base_first"):
            a, b = (ours, base) if order == "ours_first" else (base, ours)
            jobs.append({"pair_id": pid, "row_id": rid, "lang": r["lang"], "order": order,
                         "label": label_text(r["prompt"]), "A": a[rid]["output"], "B": b[rid]["output"]})
    return jobs


def parse(text):
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else None


def call(client, job):
    msg = (f"LABEL TEXT (official, English):\n{job['label']}\n\n"
           f"EXPLANATION A:\n{job['A']}\n\nEXPLANATION B:\n{job['B']}")
    for attempt in range(3):
        try:
            r = client.responses.create(model=MODEL, instructions=INSTRUCTIONS.format(lang=LANG[job["lang"]]),
                                        input=msg, max_output_tokens=16000, temperature=0,
                                        tools=[], self_improvement=False, store=False)
            v = parse(r.output_text or "")
            if v and v.get("better") in ("A", "B", "tie"):
                winner = {"A": "ours" if job["order"] == "ours_first" else "base",
                          "B": "base" if job["order"] == "ours_first" else "ours", "tie": "tie"}[v["better"]]
                errs = {"ours": v.get("meaning_errors_A" if job["order"] == "ours_first" else "meaning_errors_B", []),
                        "base": v.get("meaning_errors_B" if job["order"] == "ours_first" else "meaning_errors_A", [])}
                return {**{k: job[k] for k in ("pair_id", "row_id", "lang", "order")}, "winner": winner,
                        "errors": errs, "reason": v.get("reason", ""), "cost": r.usage.cost,
                        "tokens_in": r.usage.input_tokens, "tokens_out": r.usage.output_tokens}
        except Exception as e:  # noqa: BLE001
            err = str(e)[:200]
            continue
        err = "unparsable: " + (r.output_text or "")[:200]
    return {**{k: job[k] for k in ("pair_id", "row_id", "lang", "order")}, "winner": None, "error": err}


def summarize(calls):
    by_pair = {}
    for c in calls:
        if c.get("winner"):
            by_pair.setdefault(c["pair_id"], []).append(c)
    stats = {l: {"ours": 0, "base": 0, "tie": 0, "n": 0, "err_ours": 0, "err_base": 0} for l in list(LANG) + ["all"]}
    for pid, cs in by_pair.items():
        if len(cs) < 2:
            continue
        w = {c["winner"] for c in cs}
        final = w.pop() if len(w) == 1 else "tie"  # disagreeing orders count as a tie
        for l in (cs[0]["lang"], "all"):
            s = stats[l]
            s["n"] += 1
            s[final] += 1
            s["err_ours"] += any(c["errors"].get("ours") for c in cs)
            s["err_base"] += any(c["errors"].get("base") for c in cs)
    L = ["# Blind AI judge: ours vs base (Qwen 3.5 397B on Adaption)", "",
         "Each pair judged twice with A/B swapped; a pair counts as a win only if both orders agree, otherwise a tie.", "",
         "| Lang | Pairs | Ours wins | Base wins | Ties | Ours win rate (ties half) | Pairs with a meaning error: ours / base |",
         "|---|---|---|---|---|---|---|"]
    for l in list(LANG) + ["all"]:
        s = stats[l]
        if s["n"]:
            wr = (s["ours"] + 0.5 * s["tie"]) / s["n"]
            L.append(f"| {LANG.get(l, 'All')} | {s['n']} | {s['ours']} | {s['base']} | {s['tie']} | {100 * wr:.1f}% | "
                     f"{s['err_ours']} / {s['err_base']} |")
    cost = sum(c.get("cost") or 0 for c in calls)
    L += ["", f"Calls: {len(calls)}, failed: {sum(1 for c in calls if not c.get('winner'))}, credits used: {cost:.3f}"]
    return "\n".join(L), stats


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / ("judge_dry.jsonl" if a.limit else "judge_calls.jsonl")
    done = {}
    if out.exists():
        for l in open(out, encoding="utf-8"):
            c = json.loads(l)
            if c.get("winner"):
                done[(c["pair_id"], c["order"])] = c
    jobs = [j for j in build_jobs(a.limit) if (j["pair_id"], j["order"]) not in done]
    client = Adaption(api_key=api_key(), timeout=1200, max_retries=1)
    print(f"{len(jobs)} calls to make, {len(done)} already done")
    with ThreadPoolExecutor(a.workers) as ex, open(out, "a", encoding="utf-8") as f:
        for res in ex.map(lambda j: call(client, j), jobs):
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
            f.flush()
            done[(res["pair_id"], res["order"])] = res
            print(res["pair_id"], res["order"], res.get("winner"), res.get("error", "")[:80])
    md, _ = summarize(list(done.values()))
    (OUT / ("judge_dry_summary.md" if a.limit else "judge_summary.md")).write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
