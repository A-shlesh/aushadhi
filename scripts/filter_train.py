"""Phase 4 training-data filter: join an Adaption export back to our chunks, fix only the closing line, and keep
only rows that pass the frozen checkers plus stricter training rules.

  python -I scripts/filter_train.py --export notes/phase4/exports/pilot_kn_export.csv --lang kn \
         --source improve-kn --name pilot_kn
  -> notes/phase4/filtered/pilot_kn.jsonl (every row, kept or not, with reasons) + printed summary

Join: exact prompt text (prompts/system.txt + blank line + user_message.py) against the chunks in
data/train/selection.jsonl; Adaption's prompt columns are ignored and the user message is rebuilt by code.
Question rows (Forge / Invent) are filtered by filter_rows() from their own ingest scripts.

Rules (a row is kept only if it passes all of them)
  1. Frozen checkers (scripts/checkers.py), run on a check copy with the 3 known false-fail gaps fixed:
     Hindi "घंटों" read as hours; Kannada "ಮಾರಕ" read as death; label abbreviations with a number (HIV-1) not
     counted as an invented number. The stored completion is never changed by these.
  2. Closing line: exact. If only the last line differs (a paraphrased closing) it is replaced by code; if the
     closing is glued to the last sentence it is moved to its own line. Anything else fails.
  3. Kannada/Hindi: no Latin words outside symbol units and label abbreviations, even if the label has the word;
     Latin in brackets only for medicine names (any NLEM/US medicine name or a medicine named in the chunk facts).
  4. Stricter sentence cap: en 25, kn 20, hi 30 words (checker caps 30/25/40). Length cap = frozen checker cap.
  5. No references to other label sections ("see section", "(5.1)").
  6. No copying from gold: no 12-word run shared with any gold completion (closing line excluded).
  7. Dedupe: one row per (chunk, language, question); identical completions (case/punctuation folded) dropped.
"""
import argparse
import csv
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checkers as C  # noqa: E402  (frozen; imported, never edited)
from common import DATA, INPUTS, ROOT, read_jsonl, write_jsonl  # noqa: E402
from user_message import user_message  # noqa: E402

SYSTEM = open(os.path.join(ROOT, "prompts", "system.txt"), encoding="utf-8").read().strip()
STRICT_SENT = {"en": 25, "kn": 20, "hi": 30}
COPY_N = 12
OUT = os.path.join(ROOT, "notes", "phase4", "filtered")
CLOSING_HINT = {"en": re.compile(r"doctor|pharmacist", re.I), "kn": re.compile(r"ವೈದ್ಯ|ಫಾರ್ಮಸಿ|ಡಾಕ್ಟರ್"),
                "hi": re.compile(r"डॉक्टर|डाक्टर|चिकित्सक|फार्मासिस्ट|फ़ार्मासिस्ट|फार्मसिस्ट")}
SECTION_REF = re.compile(r"\bsee\b[^.]{0,40}\bsection|\bsections? \d|\(\d+(?:\.\d+)+\)|\b\d+\.\d+\)", re.I)
UNIT_PARTS = C.SYMBOL_UNITS | {"kg", "m2", "min", "day", "dose", "dl", "l", "hr", "h", "m", "mm", "mm3", "cm", "mcl",
                                "µl", "mmhg", "cells", "copies", "w", "v"}


def norm(s):
    return re.sub(r"\s+", " ", (s or "").replace("\r\n", "\n")).strip()


# ---------------------------------------------------------------------------------------------------------------
def medicine_lexicon():
    words = set()
    for r in read_jsonl(os.path.join(INPUTS, "sections_all.jsonl")):
        for n in (r["name_in"], r["name_us"], r["name_us_display"], *r["facts"].get("medicines", [])):
            words |= {w.lower() for w in re.findall(r"[A-Za-z]+", n) if len(w) > 2}
    return words - {"and", "acid", "with", "the", "oral", "for", "sodium", "potassium", "hydrochloride"} | {
        "acid", "sodium", "potassium", "hydrochloride"}  # salts allowed inside a bracketed name


MED_WORDS = None


def check_copy(output, chunk, lang):
    """Copy of the output with the 3 known frozen-checker false-fail gaps neutralised (for checking only)."""
    t = output
    if lang == "hi":
        t = t.replace("घंटों", "घंटे")
    if lang == "kn":
        t = t.replace("ಮಾರಕ", "ಮಾರಣಾಂತಿಕ")
    for ab in set(re.findall(r"\b([A-Z]{2,})-(\d+)\b", chunk["text"])):
        t = t.replace(f"{ab[0]}-{ab[1]}", ab[0])
        t = re.sub(r"(?<=[^\s\d(])-" + ab[1] + r"\b", "", t)  # native-script 'HIV-1' (Kannada letters + '-1')
    return t


def fix_closing(output, lang):
    """Return (output, fix or None, error or None). Only the closing line may be changed."""
    out = output.replace("\r\n", "\n").strip()
    closing = C.CLOSING[lang]
    if out.endswith(closing):
        if out.count(closing) > 1:
            return out, None, "closing line repeated"
        body = out[: -len(closing)]
        if body and not body.endswith("\n"):
            return body.rstrip() + "\n\n" + closing, "closing moved to own line", None
        return out, None, None
    if closing in out:
        return out, None, "text after the closing line"
    lines = out.split("\n")
    last = lines[-1].strip()
    if len(lines) > 1 and CLOSING_HINT[lang].search(last) and len(last.split()) <= 20:
        body = "\n".join(lines[:-1]).rstrip()
        return body + "\n\n" + closing, "paraphrased closing replaced", None
    return out, None, "closing line missing"


def strict_latin(output, chunk, lang, question=None):
    """Kannada/Hindi: Latin words only as symbol units, label abbreviations or bracketed medicine names."""
    if lang == "en":
        return []
    reasons = []
    abbrev = C._allowed_latin(chunk, {"prompt": "\n" + chunk.get("name_in", ""), "question": question})
    label_words = {w.lower() for w in re.findall(r"[A-Za-z]+", chunk["text"] + " " + (question or ""))}
    letters = set(re.findall(r"(?<![A-Za-z])([A-Z])(?![A-Za-z])", chunk["text"]))  # hepatitis B, category C

    def ok_word(w):
        w = w.strip(".'’-/")
        if not w:
            return True
        low = w.lower()
        parts = [p for p in re.split(r"[/]", low) if p]
        if low in UNIT_PARTS or all(p in UNIT_PARTS for p in parts):
            return True
        pieces = [x for x in w.split("-") if x]
        if w in letters:
            return True
        return w in abbrev or w.rstrip("s") in abbrev or all(x in abbrev or x.isdigit() for x in pieces)

    def bracket(m):
        inner = m.group(1)
        if C.NATIVE[lang].search(inner):
            return m.group(0)
        latin = C.LATIN_WORD.findall(inner)
        names = [p for w in latin if not ok_word(w) for p in re.split(r"[-.]", w.lower()) if len(p) > 2]
        if names and not all(p in MED_WORDS or p in label_words for p in names):
            reasons.append(f"Latin term in brackets ({inner[:40]})")
        return " "
    text = C.BRACKET.sub(bracket, output)
    bad = [w for w in C.LATIN_WORD.findall(text) if not ok_word(w)]
    if bad:
        reasons.append(f"Latin word {list(dict.fromkeys(bad))[:5]}")
    return reasons


def ngrams(text, n=COPY_N):
    toks = [t for t in (re.sub(r"^[^\w]+|[^\wऀ-ॿಀ-೿]+$", "", x) for x in text.lower().split()) if t]
    return {tuple(toks[i:i + n]) for i in range(len(toks) - n + 1)}


GOLD_NGRAMS = None


def gold_ngrams():
    out = {"en": set(), "kn": set(), "hi": set()}
    for f in ("gold_explanations.jsonl", "refusals.jsonl"):
        for r in read_jsonl(os.path.join(DATA, "gold", f)):
            body, _ = C.split_body(r["completion"], r["lang"])
            out[r["lang"]] |= ngrams(body)
    return out


def filter_row(row, chunk):
    """row: {lang, kind, question?, completion}. Returns (completion, reasons, fixes, check_result)."""
    global MED_WORDS, GOLD_NGRAMS
    if MED_WORDS is None:
        MED_WORDS, GOLD_NGRAMS = medicine_lexicon(), gold_ngrams()
    lang, kind, q = row["lang"], row["kind"], row.get("question")
    reasons, fixes = [], []
    out = (row["completion"] or "").replace("\r\n", "\n").strip()
    if not out:
        return out, ["empty completion"], fixes, None
    out, fix, err = fix_closing(out, lang)
    if fix:
        fixes.append(fix)
    crow = {"lang": lang, "kind": kind, "question": q, "prompt": user_message(chunk, lang, q)}
    res = C.check(crow, chunk, check_copy(out, chunk, lang))
    for m, v in res["metrics"].items():
        reasons += [f"{m}: {x}" for x in v["reasons"]]
    if err and not any("closing" in r for r in reasons):
        reasons.append(f"safety: {err}")
    reasons += [f"latin: {x}" for x in strict_latin(out, chunk, lang, q)]
    body, _ = C.split_body(out, lang)
    long_s = [len(s.split()) for s in C.sentences(body) if len(s.split()) > STRICT_SENT[lang]]
    if long_s:
        reasons.append(f"strict: sentence of {max(long_s)} words > {STRICT_SENT[lang]}")
    if SECTION_REF.search(body):
        reasons.append("strict: refers to another section")
    if ngrams(body) & GOLD_NGRAMS[lang]:
        reasons.append("copy: shares a 12-word run with gold")
    return out, reasons, fixes, res


def reason_key(r):
    """Group reasons for the summary: 'facts: dropped [...]' -> 'facts: dropped'."""
    r = re.sub(r"\[.*?\]|'.*?'|\(.*?\)|\d+", "", r)
    return re.sub(r"\s+", " ", r).strip(" :")


def summarize(rows, title):
    n = len(rows)
    kept = [r for r in rows if r["keep"]]
    print(f"\n== {title}: {n} rows, kept {len(kept)} ({100 * len(kept) / max(1, n):.0f}%)")
    for m in C.METRICS:
        app = [r for r in rows if r.get("metrics", {}).get(m) is not None]
        if app:
            ok = sum(r["metrics"][m] for r in app)
            print(f"   {m:8s} {ok}/{len(app)} ({100 * ok / len(app):.0f}%)")
    extra = Counter(r.split(":")[0] for x in rows for r in x["reasons"])
    print("   rows failing per group:", dict(Counter(g for x in rows for g in {r.split(':')[0] for r in x['reasons']})))
    print("   fixes:", dict(Counter(f for x in rows for f in x["fixes"])))
    print("   top reasons:", Counter(reason_key(r) for x in rows for r in x["reasons"]).most_common(12))
    words = [len(C.split_body(r["completion"], r["lang"])[0].split()) for r in kept]
    if words:
        print(f"   kept avg body words {sum(words) / len(words):.0f}, max {max(words)}")
    return extra


def ingest(export, lang, source, name, selection=None):
    chunks = {r["id"]: r for r in read_jsonl(os.path.join(INPUTS, "train_pool.jsonl"))}
    sel = selection or [s["id"] for s in read_jsonl(os.path.join(DATA, "train", "selection.jsonl"))]
    by_prompt = {norm(f"{SYSTEM}\n\n{user_message(chunks[i], lang)}"): i for i in sel}
    with open(export, encoding="utf-8-sig", newline="") as f:
        raw = list(csv.DictReader(f))
    out_col = next((c for c in ("enhanced_completion", "completion") if c in raw[0]), None)
    rows, seen, seen_text, unmatched = [], set(), set(), 0
    for r in raw:
        cid = by_prompt.get(norm(r.get("prompt")))
        if cid is None:
            unmatched += 1
            continue
        comp, reasons, fixes, res = filter_row({"lang": lang, "kind": "explain", "completion": r.get(out_col)},
                                               chunks[cid])
        key = re.sub(r"[\W_]+", " ", comp.lower()).strip()
        if (cid, lang) in seen:
            reasons.append("dup: second row for this chunk")
        elif key in seen_text:
            reasons.append("dup: same completion as another row")
        seen.add((cid, lang))
        seen_text.add(key)
        rows.append({"id": f"{cid}.{lang}", "chunk_id": cid, "medicine_id": chunks[cid]["medicine_id"],
                     "section": chunks[cid]["section"], "lang": lang, "kind": "explain", "source": source,
                     "prompt": user_message(chunks[cid], lang), "completion": comp, "keep": not reasons,
                     "reasons": reasons, "fixes": fixes,
                     "metrics": {m: v["pass"] for m, v in res["metrics"].items()} if res else {}})
    print(f"{export}: {len(raw)} export rows, out column '{out_col}', matched {len(rows)}, unmatched {unmatched}"
          f", prompts changed by Adaption: {sum(1 for r in raw if norm(r.get('enhanced_prompt')))}")
    path = os.path.join(OUT, f"{name}.jsonl")
    write_jsonl(path, rows)
    summarize(rows, name)
    print("   ->", os.path.relpath(path, ROOT))
    return rows


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", required=True)
    ap.add_argument("--lang", required=True, choices=["en", "kn", "hi"])
    ap.add_argument("--source", required=True)
    ap.add_argument("--name", required=True)
    a = ap.parse_args()
    ingest(a.export, a.lang, a.source, a.name)


if __name__ == "__main__":
    main()
