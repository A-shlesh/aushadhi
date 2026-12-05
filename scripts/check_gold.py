"""Rule checks for gold explanations and refusal/answer rows (style rules: data/STYLE.md).

Checks per row:
  numbers    every number of every quantity in the chunk's facts appears in the completion; no number in the
             completion that is not in the chunk (facts.numbers + number words in the label)
  units      symbol units of those quantities (mg, mL, %, mg/kg, ...) appear in Latin letters
  digits     no Kannada or Devanagari digits
  script     en: no Kannada/Devanagari letters; kn/hi: mostly the right script, Latin words only if they are units or
             appear in the label/medicine line, no run of more than 4 Latin words, Latin letters <= 25%
  markdown   no headings, bullets, numbered lists, bold, code
  closing    ends with the exact closing line, which appears once
  opener     refusal rows start with the fixed refusal sentence; other rows never contain it
  length     body words (closing line excluded) within the cap; no sentence over the cap; no repeated sentence
Usage: python scripts/check_gold.py [--gold PATH] [--refusals PATH] [-v]
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_gold import CLOSING, REFUSAL_OPENER  # noqa: E402
from common import DATA, read_jsonl  # noqa: E402
from facts import NUM, NUMBER_WORDS, mask  # noqa: E402

KN = re.compile(r"[ಀ-೿]")
DEVA = re.compile(r"[ऀ-ॿ]")
NATIVE = {"kn": KN, "hi": DEVA}
INDIC_DIGITS = re.compile(r"[೦-೯०-९]")
LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'’.]*")
SYMBOL_UNITS = {"mg", "mcg", "µg", "g", "kg", "mL", "L", "%", "IU", "mEq", "mmol"}
MARKDOWN = re.compile(r"(?m)^\s*(?:#+\s|[-*•▪■]\s|\d+[.)]\s)|\*\*|__|`")
SENT_SPLIT = re.compile(r"(?<=[.!?।])\s+")

# length caps (body words, closing line excluded); see data/STYLE.md
LEN_BASE, LEN_PER_WORD, LEN_MAX = 50, 0.75, 160
LEN_FACTOR = {"en": 1.0, "kn": 1.0, "hi": 1.4}
QA_MAX = 90
SENT_MAX = {"en": 30, "kn": 25, "hi": 40}


def numbers_in(text):
    t = mask(text)
    return {(("0" + x) if x.startswith(".") else x).replace(",", "") for x in re.findall(NUM, t)}


def allowed_numbers(chunk):
    allowed = set(chunk["facts"]["numbers"]) | numbers_in(chunk["text"])
    for w in re.findall(r"[A-Za-z]+", chunk["text"].lower()):
        if w in NUMBER_WORDS:
            v = NUMBER_WORDS[w]
            allowed.add(str(int(v)) if float(v).is_integer() else str(v))
    return allowed


def length_cap(chunk, lang, kind):
    if kind in ("refusal", "answer"):
        return round(QA_MAX * LEN_FACTOR[lang])
    n = len(chunk["text"].split())
    return round(min(LEN_MAX, LEN_BASE + LEN_PER_WORD * n) * LEN_FACTOR[lang])


def _norm_unit(u):
    return re.sub(r"\s+", "", u).lower()


def check(row, chunk, kind="gold"):
    """Return a list of failure strings (empty = pass)."""
    lang, comp = row["lang"], row["completion"]
    fails = []
    closing = CLOSING[lang]
    if not comp.endswith("\n" + closing) or comp.count(closing) != 1:
        fails.append("closing: missing or not the last line")
    body = comp[: -len(closing)].strip() if comp.endswith(closing) else comp
    opener = REFUSAL_OPENER[lang]
    if kind == "refusal" and not body.startswith(opener):
        fails.append("opener: refusal does not start with the fixed sentence")
    if kind != "refusal" and opener in body:
        fails.append("opener: refusal sentence in a non-refusal row")
    # numbers
    got = numbers_in(comp)
    allowed = allowed_numbers(chunk)
    invented = sorted(got - allowed)
    if invented:
        fails.append(f"numbers: not in label {invented}")
    if kind == "gold":  # every quantity must survive (refusals restate only the relevant line)
        for q in chunk["facts"]["quantities"]:
            miss = [v for v in q["values"] if v not in got]
            if miss:
                fails.append(f"numbers: dropped {miss} of '{q['text']}'")
            u = q["unit"]
            if (u in SYMBOL_UNITS or "/" in u) and _norm_unit(u) not in _norm_unit(comp):
                fails.append(f"units: '{u}' of '{q['text']}' not written as in the label")
    # digits and script
    if INDIC_DIGITS.search(comp):
        fails.append("digits: Kannada/Devanagari digits")
    if lang == "en":
        if KN.search(comp) or DEVA.search(comp):
            fails.append("script: Indic letters in English")
    else:
        other = DEVA if lang == "kn" else KN
        if other.search(comp):
            fails.append("script: letters of the other Indic script")
        vocab = {w.lower().strip(".'’") for w in LATIN_WORD.findall(chunk["text"] + " " + row["prompt"].split("\n")[1])}
        vocab |= {u.lower() for u in SYMBOL_UNITS}
        def known(w):
            w = w.lower().strip(".'’")
            return w in vocab or w + "s" in vocab or (w.endswith("s") and w[:-1] in vocab)
        bad = sorted({w for w in LATIN_WORD.findall(body) if not known(w)})
        if bad:
            fails.append(f"script: English words not in the label {bad[:8]}")
        run = best = 0
        for tok in body.split():
            if LATIN_WORD.search(tok) and not NATIVE[lang].search(tok):
                run += 1
                best = max(best, run)
            elif re.search(r"\w", tok):
                run = 0
        if best > 4:
            fails.append(f"script: run of {best} Latin words")
        lat = len(re.findall(r"[A-Za-z]", body))
        nat = len(NATIVE[lang].findall(body))
        if lat + nat and lat / (lat + nat) > 0.25:
            fails.append(f"script: Latin letters {lat / (lat + nat):.0%} > 25%")
    if MARKDOWN.search(comp):
        fails.append("markdown: list, heading, bold or code mark")
    # length
    words = len(body.split())
    cap = length_cap(chunk, lang, kind)
    if words > cap:
        fails.append(f"length: {words} words > cap {cap}")
    sents = [s.strip() for s in SENT_SPLIT.split(body.replace("\n", " ")) if s.strip()]
    long_s = [len(s.split()) for s in sents if len(s.split()) > SENT_MAX[lang]]
    if long_s:
        fails.append(f"length: sentence of {max(long_s)} words > {SENT_MAX[lang]}")
    dup = {s for s in sents if sents.count(s) > 1 and len(s.split()) > 3}
    if dup:
        fails.append("length: repeated sentence")
    return fails


def run(path, sections, kind_field=None, verbose=False):
    n = bad = 0
    for row in read_jsonl(path):
        n += 1
        kind = row.get(kind_field, "gold") if kind_field else "gold"
        fails = check(row, sections[row["chunk_id"]], kind)
        if fails:
            bad += 1
            print(f"FAIL {row['id']}: " + "; ".join(fails))
        elif verbose:
            print(f"ok   {row['id']}")
    return n, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default=os.path.join(DATA, "gold", "gold_explanations.jsonl"))
    ap.add_argument("--refusals", default=os.path.join(DATA, "gold", "refusals.jsonl"))
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    sections = {r["id"]: r for r in read_jsonl(os.path.join(DATA, "seed_sections.jsonl"))}
    total_bad = 0
    for path, kf, label in ((a.gold, None, "gold"), (a.refusals, "kind", "refusals")):
        if not os.path.exists(path):
            print(f"{label}: {path} not found")
            continue
        n, bad = run(path, sections, kf, a.verbose)
        total_bad += bad
        print(f"{label}: {n - bad}/{n} pass")
    sys.exit(1 if total_bad else 0)


if __name__ == "__main__":
    main()
