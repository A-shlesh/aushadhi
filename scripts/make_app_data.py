"""Build the Android app's medicine asset from data/inputs/sections_all.jsonl.

Writes android/app/src/main/assets/medicines.json: 205 medicines, each with its label sections in the
FORMAT.md order, each section with its cleaned chunks (with reviewed display corrections) and the
quality flags (table, trial_data, ...). The app builds prompts from these with its port of user_message.py.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))  # Also support python -I.
from app_passages import app_text

SRC = ROOT / "data" / "inputs" / "sections_all.jsonl"
OUT = ROOT / "android" / "app" / "src" / "main" / "assets" / "medicines.json"

ORDER = ["boxed_warning", "uses", "purpose", "dosage", "directions", "contraindications", "do_not_use", "warnings",
         "otc_warnings", "ask_doctor", "ask_doctor_or_pharmacist", "when_using", "stop_use", "side_effects",
         "pregnancy", "pregnancy_breastfeeding", "children", "overdose"]


def main():
    rows = [json.loads(line) for line in open(SRC, encoding="utf-8")]
    meds = {}
    for r in rows:
        date = str(r["effective_time"])
        m = meds.setdefault(r["medicine_id"], {"id": r["medicine_id"], "name_in": r["name_in"],
                                               "label_date": f"{date[:4]}-{date[4:6]}-{date[6:8]}",
                                               "set_id": r["set_id"],
                                               "name_us": r["name_us_display"], "rx_otc": r["rx_otc"],
                                               "route": r["route"], "sections": {}})
        s = m["sections"].setdefault(r["section"], {"section": r["section"], "title": r["section_title"], "chunks": []})
        s["chunks"].append((r["chunk_index"], app_text(r), r["flags"]))
    out = []
    for m in sorted(meds.values(), key=lambda m: m["name_in"].lower()):
        secs = []
        for key in sorted(m["sections"], key=ORDER.index):
            s = m["sections"][key]
            ch = sorted(s["chunks"])
            secs.append({"section": key, "title": s["title"], "chunks": [t for _, t, _ in ch],
                         "flags": [f for _, _, f in ch]})
        m["sections"] = secs
        out.append(m)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT}: {len(out)} medicines, {sum(len(s['chunks']) for m in out for s in m['sections'])} chunks, "
          f"{OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
