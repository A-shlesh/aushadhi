"""Phase 4 Forge pilot: write raw openFDA label documents (train medicines only) as plain-text files for Adaption Forge.

  python -I scripts/forge_docs.py   -> notes/phase4/forge/docs/<medicine_id>.txt

Each file = the label we picked for that medicine (same set_id as data/inputs/train_pool.jsonl), every text field
in label order with its field name as a heading. Raw text: no cleaning, so Forge sees the real document.
"""
import glob
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import INPUTS, RAW, ROOT, SPLITS, read_jsonl  # noqa: E402

MEDICINES = ["paracetamol", "ibuprofen", "cetirizine", "omeprazole", "metformin", "amlodipine", "amoxicillin",
             "azithromycin", "salbutamol", "atorvastatin"]
SKIP_FIELDS = {"set_id", "id", "version", "effective_time", "openfda", "spl_product_data_elements",
               "package_label_principal_display_panel", "spl_unclassified_section", "references", "how_supplied",
               "storage_and_handling", "package_label", "spl_indexing_data_elements"}
OUT = os.path.join(ROOT, "notes", "phase4", "forge", "docs")


def main():
    train = {l.split("\t")[0] for l in open(os.path.join(SPLITS, "train_medicines.txt"), encoding="utf-8")
             if l.strip() and not l.startswith("#")}
    assert set(MEDICINES) <= train, set(MEDICINES) - train
    pick = {}
    for r in read_jsonl(os.path.join(INPUTS, "train_pool.jsonl")):
        if r["medicine_id"] in MEDICINES:
            pick.setdefault(r["set_id"], r)
    found = {}
    for f in glob.glob(os.path.join(RAW, "openfda", "*")):
        op = gzip.open if f.endswith(".gz") else open
        with op(f, "rt", encoding="utf-8") as fh:
            d = json.load(fh)
        for res in (d.get("response") or {}).get("results") or []:
            if res.get("set_id") in pick:
                found[res["set_id"]] = res
    os.makedirs(OUT, exist_ok=True)
    for sid, row in pick.items():
        res = found[sid]
        lines = [f"Medicine: {row['name_in']} (US label: {row['name_us']})", f"openFDA set_id: {sid}", ""]
        for k, v in res.items():
            if k in SKIP_FIELDS or k.endswith("_table") or not isinstance(v, list):
                continue
            text = "\n".join(x for x in v if isinstance(x, str)).strip()
            if text:
                lines += [k.replace("_", " ").upper(), text, ""]
        p = os.path.join(OUT, f"{row['medicine_id']}.txt")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
        print(f"{row['medicine_id']:13s} {row['rx_otc']:3s} {os.path.getsize(p):7d} bytes")


if __name__ == "__main__":
    main()
