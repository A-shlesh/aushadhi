"""Test fixtures for the Android app's Kotlin ports of user_message() and chunk().

Writes android/app/src/test/resources/fixtures.json:
- user_message: 10 rows (all 3 languages, with and without the US name, 3 with a Question: line) and the exact
  text scripts/user_message.py builds for them;
- chunk: 10 real label texts (multi-chunk sections joined back together, plus one long run-on text) and the pieces
  scripts/label_text.chunk() returns for them.
The Kotlin unit tests must reproduce both byte for byte.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from label_text import chunk  # noqa: E402
from user_message import user_message  # noqa: E402

OUT = ROOT / "android" / "app" / "src" / "test" / "resources" / "fixtures.json"


def load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8")]


def main():
    rows = load(ROOT / "data" / "inputs" / "sections_all.jsonl")
    by_id = {r["id"]: r for r in rows}
    tests = load(ROOT / "eval" / "test_rows.jsonl")

    um = []
    # 7 plain rows: a mix of languages, US-name cases (paracetamol gets "(US name: ...)", metformin does not)
    plain = [("paracetamol.stop_use.0", "en"), ("metformin.contraindications.0", "kn"), ("paracetamol.directions.0", "hi"),
             ("mesalazine.uses.0", "en"), ("mesalazine.dosage.0", "kn"), ("amoxicillin.dosage.0", "hi"),
             ("salbutamol.uses.0", "kn")]
    for cid, lang in plain:
        r = by_id.get(cid) or next(x for x in rows if x["id"].startswith(cid.split(".")[0] + "."))
        um.append({"row": {k: r[k] for k in ("name_in", "name_us_display", "section_title", "text")},
                   "lang": lang, "question": None, "expected": user_message(r, lang)})
    # 3 question rows from the frozen eval (refusal + answer, one non-English question)
    qrows = [t for t in tests if t.get("question")]
    picks = [qrows[0]] + [t for t in qrows if t["lang"] == "kn"][:1] + [t for t in qrows if t["kind"] == "answer"][:1]
    for t in picks:
        r = by_id[t["chunk_id"]]
        exp = user_message(r, t["lang"], t["question"])
        assert exp == t["prompt"], t["id"]  # the frozen eval prompt is the reference
        um.append({"row": {k: r[k] for k in ("name_in", "name_us_display", "section_title", "text")},
                   "lang": t["lang"], "question": t["question"], "expected": exp})

    ch = []
    groups = {}
    for r in rows:
        groups.setdefault((r["medicine_id"], r["section"]), []).append(r)
    multi = [g for g in groups.values() if len(g) >= 2]
    multi.sort(key=lambda g: -sum(len(x["text"]) for x in g))
    step = max(1, len(multi) // 9)
    for g in multi[::step][:9]:
        text = "\n".join(x["text"] for x in sorted(g, key=lambda x: x["chunk_index"]))
        ch.append({"id": g[0]["id"].rsplit(".", 1)[0], "text": text, "expected": chunk(text)})
    # one long run-on text with a sentence over 1,200 chars (exercises the '; ' / ', ' cut)
    long_sent = ", ".join(f"take care with item number {i} of the list" for i in range(60)) + "."
    text = "Read all of this. " + long_sent + " Ask a doctor."
    ch.append({"id": "synthetic.long_sentence", "text": text, "expected": chunk(text)})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"user_message": um, "chunk": ch}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT}: {len(um)} user_message, {len(ch)} chunk cases "
          f"({sum(len(c['expected']) for c in ch)} pieces)")


if __name__ == "__main__":
    main()
