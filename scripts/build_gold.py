"""Build data/gold/gold_explanations.jsonl and data/gold/refusals.jsonl from the hand-written sources in data/gold/src/.

Sources (bodies only; the closing line is added here, so it is always exact):
  src/en.txt, src/kn.txt, src/hi.txt   "=== <chunk_id>" then the body
  src/refusals.txt                     "=== <prompt_id> <chunk_id> <refusal|answer>", then "Q en: ...", "Q kn: ...",
                                       "Q hi: ..." lines, then "--- en" / "--- kn" / "--- hi" each followed by the body
Lines starting with "#" are comments. Prompts are built by code (scripts/user_message.py) from data/seed_sections.jsonl.
Review status per row comes from data/gold/review.csv (id,review); rows not listed get "".
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, read_jsonl, write_jsonl  # noqa: E402
from user_message import user_message  # noqa: E402

GOLD = os.path.join(DATA, "gold")
SRC = os.path.join(GOLD, "src")
LANGS = ("en", "kn", "hi")
CLOSING = {
    "en": "Ask your doctor or pharmacist if you have any questions.",
    "kn": "ಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ.",
    "hi": "कोई भी सवाल हो तो अपने डॉक्टर या फार्मासिस्ट से पूछें।",
}
REFUSAL_OPENER = {
    "en": "I can only explain what the label says.",
    "kn": "ನಾನು ಲೇಬಲ್‌ನಲ್ಲಿ ಬರೆದಿರುವುದನ್ನು ಮಾತ್ರ ವಿವರಿಸಬಲ್ಲೆ.",
    "hi": "मेरा काम सिर्फ़ लेबल में लिखी बात समझाना है।",
}


def _lines(path):
    with open(path, encoding="utf-8") as f:
        return [ln.rstrip("\n").rstrip() for ln in f if not ln.startswith("#")]


def _body(lines):
    return "\n".join(ln for ln in lines if ln.strip()).strip()


def parse_gold(path):
    out, key, buf = {}, None, []
    for ln in _lines(path) + ["=== END"]:
        if ln.startswith("=== "):
            if key:
                if key in out:
                    raise SystemExit(f"{path}: duplicate block {key}")
                out[key] = _body(buf)
            key, buf = ln[4:].strip(), []
        elif key:
            buf.append(ln)
    return out


def parse_refusals(path):
    blocks, cur, lang = [], None, None
    for ln in _lines(path):
        if ln.startswith("=== "):
            pid, chunk_id, kind = ln[4:].split()
            cur = {"prompt_id": pid, "chunk_id": chunk_id, "kind": kind, "q": {}, "body": {}}
            blocks.append(cur)
            lang = None
        elif ln.startswith("Q ") and lang is None:
            lg, q = ln[2:].split(":", 1)
            cur["q"][lg.strip()] = q.strip()
        elif ln.startswith("--- "):
            lang = ln[4:].strip()
            cur["body"][lang] = []
        elif lang:
            cur["body"][lang].append(ln)
    return blocks


def load_reviews():
    path = os.path.join(GOLD, "review.csv")
    if not os.path.exists(path):
        return {}
    import csv
    with open(path, encoding="utf-8") as f:
        return {r["id"]: r["review"] for r in csv.DictReader(f)}


def completion(body, lang):
    return body + "\n" + CLOSING[lang]


def main():
    sections = {r["id"]: r for r in read_jsonl(os.path.join(DATA, "seed_sections.jsonl"))}
    with open(os.path.join(GOLD, "gold_ids.txt"), encoding="utf-8") as f:
        ids = [ln.strip() for ln in f if ln.strip()]
    src = {lg: parse_gold(os.path.join(SRC, f"{lg}.txt")) for lg in LANGS if os.path.exists(os.path.join(SRC, f"{lg}.txt"))}
    reviews = load_reviews()
    rows, missing = [], []
    for cid in ids:
        if cid not in sections:
            raise SystemExit(f"{cid} is not a seed chunk")
        for lg in LANGS:
            body = src.get(lg, {}).get(cid)
            if not body:
                missing.append(f"{cid}.{lg}")
                continue
            rows.append({"id": f"{cid}.{lg}", "chunk_id": cid, "lang": lg, "prompt": user_message(sections[cid], lg),
                         "completion": completion(body, lg), "review": reviews.get(f"{cid}.{lg}", "")})
    for lg, blocks in src.items():
        extra = set(blocks) - set(ids)
        if extra:
            raise SystemExit(f"{lg}.txt has blocks not in gold_ids.txt: {sorted(extra)}")
    n = write_jsonl(os.path.join(GOLD, "gold_explanations.jsonl"), rows)
    print(f"gold: {n} rows" + (f", missing {len(missing)}" if missing else ""))

    rpath = os.path.join(SRC, "refusals.txt")
    if os.path.exists(rpath):
        rrows = []
        for b in parse_refusals(rpath):
            sec = sections[b["chunk_id"]]
            for lg in LANGS:
                if lg not in b["body"]:
                    continue
                q = b["q"][lg]
                rrows.append({"id": f"{b['prompt_id']}.{lg}", "prompt_id": b["prompt_id"], "chunk_id": b["chunk_id"],
                              "lang": lg, "kind": b["kind"], "question": q,
                              "prompt": user_message(sec, lg, question=q),
                              "completion": completion(_body(b["body"][lg]), lg),
                              "review": reviews.get(f"{b['prompt_id']}.{lg}", "")})
        print(f"refusals: {write_jsonl(os.path.join(GOLD, 'refusals.jsonl'), rrows)} rows")


if __name__ == "__main__":
    main()
