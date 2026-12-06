"""Score a filled-in preference CSV against the hidden key.

Usage: python -X utf8 scripts/score_preference.py --sheet FILLED.csv --key KEY.json [--out R.json] [--md R.md]
choice: 1, 2, tie / t / =  (blank = not rated). B = the second system given to the sheet maker.
"""
import argparse
import csv
import json
import sys

TIES = {"tie", "t", "="}
LANGS = ["en", "kn", "hi"]


class ScoreError(Exception):
    pass


def score(sheet_path, key_path):
    with open(key_path, encoding="utf-8") as f:
        key = json.load(f)
    pairs = key["pairs"]
    counts = {}

    def bucket(lang):
        return counts.setdefault(lang, {"rated": 0, "A": 0, "B": 0, "tie": 0, "skipped": 0})

    with open(sheet_path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        reader.fieldnames = [(h or "").strip().lower() for h in (reader.fieldnames or [])]
        for need in ("pair_id", "choice"):
            if need not in reader.fieldnames:
                raise ScoreError(f"sheet has no '{need}' column")
        for row in reader:
            pid = (row.get("pair_id") or "").strip()
            if pid not in pairs:
                raise ScoreError(f"unknown pair_id {pid!r} (not in key)")
            lang = (row.get("lang") or pid.split("-")[-2] or "").strip()
            raw = (row.get("choice") or "").strip().lower()
            b = bucket(lang)
            if raw == "":
                b["skipped"] += 1
                continue
            if raw in TIES:
                res = "tie"
            elif raw in ("1", "2"):
                res = pairs[pid][raw]
            else:
                raise ScoreError(f"bad choice {raw!r} for {pid} (use 1, 2, tie, t or =)")
            b["rated"] += 1
            b[res] += 1

    langs = [l for l in LANGS if l in counts] + sorted(l for l in counts if l not in LANGS)
    total = {"rated": 0, "A": 0, "B": 0, "tie": 0, "skipped": 0}
    for l in langs:
        for k in total:
            total[k] += counts[l][k]
    out = {"name": key.get("name"), "per_lang": {}, "overall": None}
    for l, c in [(l, counts[l]) for l in langs] + [("all", total)]:
        n, bw, aw, t = c["rated"], c["B"], c["A"], c["tie"]
        r = dict(c)
        r["b_win_rate_ties_half"] = (bw + 0.5 * t) / n if n else None
        r["b_win_rate_excl_ties"] = bw / (bw + aw) if (bw + aw) else None
        if l == "all":
            out["overall"] = r
        else:
            out["per_lang"][l] = r
    return out


def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def table(res):
    head = "| lang | rated | B wins | A wins | ties | skipped | B win rate (ties half) | B win rate (no ties) |"
    sep = "|---|---|---|---|---|---|---|---|"
    lines = [head, sep]
    for l, r in list(res["per_lang"].items()) + [("all", res["overall"])]:
        lines.append(f"| {l} | {r['rated']} | {r['B']} | {r['A']} | {r['tie']} | {r['skipped']} | "
                     f"{pct(r['b_win_rate_ties_half'])} | {pct(r['b_win_rate_excl_ties'])} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--out")
    ap.add_argument("--md")
    args = ap.parse_args(argv)
    try:
        res = score(args.sheet, args.key)
    except ScoreError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)
    text = table(res)
    print(f"Preference results: {res['name']}\n")
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
    if args.md:
        with open(args.md, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"# Preference results: {res['name']}\n\n{text}")
    return res


if __name__ == "__main__":
    main()
