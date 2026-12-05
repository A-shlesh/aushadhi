"""Phase 0 samples, built by code from real openFDA labels (stdlib only).

  python -X utf8 -I scripts/make_phase0_samples.py

Writes
* eval/smoke/rows.jsonl            3 label chunks x English/Kannada/Hindi, for the local model smoke test
* notes/adaption_tests/chunks.jsonl 20 label chunks for the hand-run Adaption tests (git-ignored)

Every medicine used here is listed in data/splits/forced_train.txt: Phase 1 must put them in the train pool
(never test), because these chunks are seen by the Adaption tests and the smoke test.
The user-message format is the draft in data/FORMAT.md.
"""
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, SPLITS, write_jsonl  # noqa: E402
from label_text import chunk, clean, pick_label  # noqa: E402
from openfda import labels_for_generic  # noqa: E402

LANGS = {"en": "English", "kn": "Kannada", "hi": "Hindi"}

SECTION_TITLES = {
    "boxed_warning": "Boxed warning", "indications_and_usage": "Uses", "dosage_and_administration": "Dosage",
    "contraindications": "Who should not take it", "warnings_and_cautions": "Warnings and precautions",
    "warnings": "Warnings", "adverse_reactions": "Side effects", "pregnancy": "Pregnancy",
    "pediatric_use": "Use in children", "overdosage": "Overdose", "purpose": "Purpose",
    "do_not_use": "Do not use", "ask_doctor": "Ask a doctor before use",
    "ask_doctor_or_pharmacist": "Ask a doctor or pharmacist before use", "stop_use": "Stop use and ask a doctor",
    "when_using": "When using this product", "pregnancy_or_breast_feeding": "Pregnancy or breast-feeding",
    "directions": "Directions",
}

# (Indian name, US generic name in openFDA, preferred route)
MEDS = {
    "paracetamol": ("Paracetamol", "acetaminophen", "ORAL"),
    "metformin": ("Metformin", "metformin hydrochloride", "ORAL"),
    "amoxicillin": ("Amoxicillin", "amoxicillin", "ORAL"),
    "salbutamol": ("Salbutamol", "albuterol sulfate", "RESPIRATORY (INHALATION)"),
    "amlodipine": ("Amlodipine", "amlodipine besylate", "ORAL"),
    "ibuprofen": ("Ibuprofen", "ibuprofen", "ORAL"),
    "cetirizine": ("Cetirizine", "cetirizine hydrochloride", "ORAL"),
    "omeprazole": ("Omeprazole", "omeprazole", "ORAL"),
    "atorvastatin": ("Atorvastatin", "atorvastatin calcium", "ORAL"),
    "azithromycin": ("Azithromycin", "azithromycin", "ORAL"),
}

SMOKE = [("paracetamol", "warnings", 0), ("metformin", "dosage_and_administration", 0),
         ("amoxicillin", "contraindications", 0)]

ADAPTION = [
    ("paracetamol", "do_not_use", 0), ("paracetamol", "stop_use", 0), ("paracetamol", "directions", 0),
    ("metformin", "boxed_warning", 0), ("metformin", "contraindications", 0),
    ("amoxicillin", "indications_and_usage", 0), ("amoxicillin", "adverse_reactions", 0),
    ("salbutamol", "indications_and_usage", 0), ("salbutamol", "overdosage", 0),
    ("amlodipine", "indications_and_usage", 0), ("amlodipine", "adverse_reactions", 0),
    ("ibuprofen", "do_not_use", 0), ("ibuprofen", "stop_use", 0), ("ibuprofen", "warnings", 0),
    ("cetirizine", "ask_doctor", 0), ("cetirizine", "directions", 0),
    ("cetirizine", "when_using", 0), ("omeprazole", "indications_and_usage", 0),
    ("atorvastatin", "contraindications", 0), ("azithromycin", "pediatric_use", 0),
]

# OTC Drug Facts "directions" live in openFDA's dosage_and_administration field.
FIELD = {"directions": "dosage_and_administration"}


def section_text(med, section, idx):
    name_in, name_us, route = MEDS[med]
    field = FIELD.get(section, section)
    # one label per medicine, the one holding the most of the sections this script uses for it
    want = tuple(FIELD.get(s, s) for m, s, _ in SMOKE + ADAPTION if m == med)
    lab = pick_label(labels_for_generic(name_us), route, want)
    if not lab or not lab.get(field):
        raise SystemExit(f"no {field} for {name_us}")
    parts = chunk(clean(lab[field][0], field))
    return lab, parts[idx], len(parts)


def prompt(lang, name_in, name_us, section, text):
    us = f" (US name: {name_us})" if name_us.split()[0] != name_in.lower() else ""
    return (f"Language: {LANGS[lang]}\nMedicine: {name_in}{us}\nSection: {SECTION_TITLES[section]}\n"
            f"Label text:\n{text}")


def row(med, section, idx, lang=None):
    name_in, name_us, _ = MEDS[med]
    lab, text, n = section_text(med, section, idx)
    r = {"id": f"{med}.{section}.{idx}" + (f".{lang}" if lang else ""), "medicine": med, "name_in": name_in,
         "name_us": name_us, "set_id": lab["set_id"], "effective_time": lab.get("effective_time"),
         "rx_otc": (lab.get("openfda", {}).get("product_type") or ["?"])[0], "section": section,
         "chunk_index": idx, "n_chunks": n, "text": text}
    if lang:
        r["lang"] = lang
        r["prompt"] = prompt(lang, name_in, name_us, section, text)
    return r


def main():
    smoke = [row(m, s, i, lang) for m, s, i in SMOKE for lang in LANGS]
    print("smoke rows:", write_jsonl(os.path.join(ROOT, "eval", "smoke", "rows.jsonl"), smoke))
    ad = [row(m, s, i) for m, s, i in ADAPTION]
    print("adaption chunks:", write_jsonl(os.path.join(ROOT, "notes", "adaption_tests", "chunks.jsonl"), ad))
    meds = sorted({m for m, _, _ in SMOKE + ADAPTION})
    os.makedirs(SPLITS, exist_ok=True)
    with open(os.path.join(SPLITS, "forced_train.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# Medicines used in Phase 0 (smoke test + Adaption tests). Phase 1 must keep them out of test.\n")
        for m in meds:
            f.write(f"{MEDS[m][0]}\t{MEDS[m][1]}\n")
    for r in ad:
        print(f"{r['id']:40s} {r['rx_otc'][:10]:10s} {len(r['text']):5d} chars, {r['n_chunks']} chunks")
    write_adaption_csvs(ad)


def numbers(text):
    return set(re.findall(r"\d+(?:[.,]\d+)?", text.replace(",000", "000")))


def write_adaption_csvs(ad):
    """kn_direct_20.csv (prompt) and hi_expand_20.csv (prompt + hand-written English completion).
    The completions are test-only: never training data, never prompt examples."""
    d = os.path.join(ROOT, "notes", "adaption_tests")
    comp_path = os.path.join(d, "hi_completions.json")
    if not os.path.exists(comp_path):
        print("no hi_completions.json yet; CSVs not written")
        return
    comp = json.load(open(comp_path, encoding="utf-8"))
    with open(os.path.join(d, "kn_direct_20.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["prompt"])
        for r in ad:
            w.writerow([prompt("kn", r["name_in"], r["name_us"], r["section"], r["text"])])
    bad = 0
    with open(os.path.join(d, "hi_expand_20.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["prompt", "completion"])
        for r in ad:
            c = comp[r["id"]]
            missing = numbers(r["text"]) - numbers(c)
            if missing:
                bad += 1
                print(f"  numbers missing in completion {r['id']}: {sorted(missing)}")
            w.writerow([prompt("en", r["name_in"], r["name_us"], r["section"], r["text"]), c])
    print(f"adaption CSVs written; {bad} completions miss a number")


if __name__ == "__main__":
    main()
