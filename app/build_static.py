"""Build the data file for the static web page (app/static), the version that runs as a free Hugging Face Space.

It reuses app.py, so the saved answers, notices, warnings and results table are the same as in the Gradio demo.
Only passages that have a saved answer are included.

Run from the repo root:  python -I app/build_data.py  then  python app/build_static.py
"""
import gzip
import json
import os
import re

import app
from markdown_it import MarkdownIt  # installed with gradio

OUT = os.path.join(app.APP, "static", "data.json")
LANGS = ("en", "kn", "hi")


def main():
    assert not app.LIVE, "unset AUSHADHI_LIVE: the static page shows saved answers only"
    md = MarkdownIt("commonmark").enable("table")
    medicines = []
    for name in app.MED_CHOICES:
        passages = []
        for section, rows in app.MEDS[name].items():
            for i, row in enumerate(rows):
                prepared = {x: app.prepared_example(row, x) for x in LANGS}
                if row["id"] in app.TEST_CHUNKS or all(prepared.values()):
                    passages.append({"id": row["id"], "section": section, "part": i + 1, "parts": len(rows),
                                     "text": row["text"], "prepared": prepared if all(prepared.values()) else None})
        if passages:
            medicines.append({"id": rows[0]["medicine_id"], "name": name, "test": name in app.TEST_MEDS,
                              "native": app.UI["spellings"].get(rows[0]["medicine_id"]), "passages": passages})
    medicines.sort(key=lambda m: not m["test"])
    keep = ("id", "chunk_id", "lang", "question", "ours", "base", "ours_pass", "base_pass")
    answers = [{k: s[k] for k in keep} for s in app.SAVED]
    shown = {p["id"] for m in medicines for p in m["passages"]}
    assert {a["chunk_id"] for a in answers} <= shown
    about = {x: app.HOW_BUILT if x == "en" else
             "\n\n".join(app.ui(x, k) for k in ("about_work", "about_limits", "evaluation_note")) for x in LANGS}
    # This page has no star marks and shows one language at a time, so the two lines about those are dropped or reworded.
    for old, new in ((" (marked ★)", ""), ("The English version beside it is a separate explanation, not a check of the "
                                            "Kannada/Hindi text. ", "")):
        pattern = r"\s+".join(re.escape(w) for w in old.split())
        assert len(re.findall(pattern, about["en"])) == 1, old
        about["en"] = re.sub(r"\s*" + pattern, new, about["en"])
    strings = {k: [x.replace(" (★)", "") for x in v] for k, v in app.UI["strings"].items()
               if k not in ("saved", "live", "separate", "unavailable", "hint", "optional", "ask_long")}
    data = {"strings": strings, "medicines": medicines, "answers": answers, "safety": md.render(app.SAFETY),
            "notice": {x: md.render(app.SAVED_NOTICE[x]) for x in LANGS},
            "about": {x: md.render(about[x]) for x in LANGS}}
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with open(OUT, "wb") as f:
        f.write(raw)
    with open(OUT + ".gz", "wb") as f:  # about a sixth of the size, for slow connections
        f.write(gzip.compress(raw, 9, mtime=0))
    print(f"{len(medicines)} medicines, {len(shown)} passages, {len(answers)} saved answers -> {OUT}")


if __name__ == "__main__":
    main()
