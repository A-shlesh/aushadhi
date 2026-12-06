"""Build a blind A/B preference sheet (CSV + HTML) and a separate hidden key.

Usage:
  python -X utf8 scripts/make_preference_sheet.py --a PRED_A.jsonl --b PRED_B.jsonl \
      --rows eval/test_rows.jsonl [more row files] --name NAME [--n 50] [--seed 13] \
      [--kinds explain] [--out-dir notes/review] [--key-dir notes/preference_keys]

Writes <out-dir>/preference_<name>.csv and .html (no system names) and
<key-dir>/preference_<name>.key.json (the A/B mapping).
Prediction text comes from "output", else "completion".
"""
import argparse
import csv
import html
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, read_jsonl  # noqa: E402

LANGS = ["en", "kn", "hi"]
FIELDS = ["pair_id", "lang", "medicine", "section", "question", "label_text",
          "output_1", "output_2", "choice", "note"]


def load_preds(path):
    d = {}
    for r in read_jsonl(path):
        if "id" not in r:
            continue
        text = r.get("output")
        if text is None:
            text = r.get("completion")
        if text is not None:
            d[r["id"]] = str(text)
    return d


def parse_prompt(prompt):
    """Return (medicine, section, question, label_text) from a row prompt."""
    medicine = section = question = ""
    lines = prompt.split("\n")
    label_lines = []
    in_label = False
    for ln in lines:
        if in_label:
            label_lines.append(ln)
        elif ln.startswith("Label text:"):
            in_label = True
            rest = ln[len("Label text:"):].strip()
            if rest:
                label_lines.append(rest)
        elif ln.startswith("Medicine:"):
            medicine = ln[len("Medicine:"):].strip()
        elif ln.startswith("Section:"):
            section = ln[len("Section:"):].strip()
        elif ln.startswith("Question:"):
            question = ln[len("Question:"):].strip()
    return medicine, section, question, "\n".join(label_lines).strip()


def load_rows(paths):
    rows = {}
    for p in paths:
        for r in read_jsonl(p):
            if "id" in r and "prompt" in r:
                rows.setdefault(r["id"], r)
    return rows


def build_pairs(pa, pb, rows, name, n, seed, kinds):
    """Return (pairs list for sheet, key pairs dict)."""
    rng = random.Random(seed)
    by_lang = {l: [] for l in LANGS}
    for rid in sorted(rows):
        r = rows[rid]
        kind = r.get("kind") or "explain"
        if kind not in kinds or rid not in pa or rid not in pb:
            continue
        if r.get("lang") in by_lang:
            by_lang[r["lang"]].append(rid)
    pairs, key = [], {}
    for lang in LANGS:
        ids = by_lang[lang]
        chosen = rng.sample(ids, min(n, len(ids)))
        for i, rid in enumerate(chosen, 1):
            a_first = rng.random() < 0.5
            o1, o2 = (pa[rid], pb[rid]) if a_first else (pb[rid], pa[rid])
            med, sec, q, label = parse_prompt(rows[rid]["prompt"])
            pid = f"{name}-{lang}-{i:03d}"
            pairs.append({"pair_id": pid, "lang": lang, "medicine": med, "section": sec,
                          "question": q, "label_text": label,
                          "output_1": o1, "output_2": o2, "choice": "", "note": ""})
            key[pid] = {"id": rid, "1": "A" if a_first else "B", "2": "B" if a_first else "A"}
    return pairs, key


def html_page(name, pairs):
    e = html.escape
    cards = []
    for p in pairs:
        q = f'<div class="q"><b>Question:</b> {e(p["question"])}</div>' if p["question"] else ""
        cards.append(
            f'<section class="card"><h2>{e(p["pair_id"])} &middot; {e(p["lang"])} &middot; '
            f'{e(p["medicine"])} &middot; {e(p["section"])}</h2>{q}'
            f'<div class="grid"><div class="col"><h3>Label text</h3><div class="t">{e(p["label_text"])}</div></div>'
            f'<div class="col"><h3>Output 1</h3><div class="t">{e(p["output_1"])}</div></div>'
            f'<div class="col"><h3>Output 2</h3><div class="t">{e(p["output_2"])}</div></div></div></section>')
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Preference sheet {e(name)}</title>
<style>
body {{ font:16px/1.45 system-ui,"Segoe UI",sans-serif; background:#f6f7f9; color:#1b1f24; margin:0; padding:16px; }}
.card {{ background:#fff; border:1px solid #d8dde3; border-radius:8px; padding:12px; margin:0 auto 16px; max-width:1400px; }}
h2 {{ font-size:1rem; margin:0 0 8px; }} h3 {{ font-size:.85rem; color:#5b6570; margin:0 0 4px; }}
.q {{ margin-bottom:8px; }}
.grid {{ display:grid; grid-template-columns:1fr 1fr 1fr; gap:12px; }}
.t {{ white-space:pre-wrap; overflow-wrap:anywhere; }}
.col {{ border:1px solid #e3e6ea; border-radius:6px; padding:8px; }}
@media (max-width:900px) {{ .grid {{ grid-template-columns:1fr; }} }}
</style></head><body>
<h1>Preference sheet {e(name)}</h1>
<p>Pick the better output (1, 2 or tie) in the CSV, in the choice column. Correct facts from the label first, then clear natural wording.</p>
{''.join(cards)}
</body></html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--rows", required=True, nargs="+")
    ap.add_argument("--name", required=True)
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--kinds", default="explain")
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "notes", "review"))
    ap.add_argument("--key-dir", default=os.path.join(ROOT, "notes", "preference_keys"))
    args = ap.parse_args(argv)

    kinds = {k.strip() for k in args.kinds.split(",") if k.strip()}
    pairs, key = build_pairs(load_preds(args.a), load_preds(args.b), load_rows(args.rows),
                             args.name, args.n, args.seed, kinds)
    if not pairs:
        sys.exit("no ids present in A, B and rows with the chosen kinds")

    os.makedirs(args.out_dir, exist_ok=True)
    os.makedirs(args.key_dir, exist_ok=True)
    csv_path = os.path.join(args.out_dir, f"preference_{args.name}.csv")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(pairs)
    html_path = os.path.join(args.out_dir, f"preference_{args.name}.html")
    with open(html_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(html_page(args.name, pairs))
    key_path = os.path.join(args.key_dir, f"preference_{args.name}.key.json")
    with open(key_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"name": args.name, "seed": args.seed, "a_path": args.a, "b_path": args.b,
                   "pairs": key}, f, ensure_ascii=False, indent=2)
    per = {l: sum(1 for p in pairs if p["lang"] == l) for l in LANGS}
    print(f"{len(pairs)} pairs {per}\n  {csv_path}\n  {html_path}\n  {key_path}")
    return pairs, key


if __name__ == "__main__":
    main()
