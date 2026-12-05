"""Build data/name_map.csv: NLEM (Indian/INN) name -> US openFDA generic name with salt + plain display names.

  python -X utf8 -I scripts/name_map.py

Input: data/name_map_draft.csv (NLEM row -> plain display name, US base name without salt, kind, needs_review),
a hand-checkable draft. This script finds the salt form by code: one openFDA count query per medicine lists every
`openfda.generic_name` that contains the base name with its label count; we keep the most common name made of
the base words plus salt words only (single ingredient) or of exactly the combination's ingredients.
Nothing is guessed: if no generic name fits, name_us stays empty and the reason is written.
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA  # noqa: E402
from openfda import count_terms  # noqa: E402

DRAFT = os.path.join(DATA, "name_map_draft.csv")
OUT = os.path.join(DATA, "name_map.csv")

SALT_WORDS = {
    "hydrochloride", "hcl", "sodium", "potassium", "calcium", "magnesium", "sulfate", "sulphate", "besylate",
    "maleate", "mesylate", "tartrate", "citrate", "phosphate", "acetate", "fumarate", "succinate", "bromide",
    "chloride", "hydrobromide", "monohydrate", "dihydrate", "trihydrate", "anhydrous", "disodium", "dipropionate",
    "propionate", "valerate", "furoate", "lactate", "gluconate", "malate", "bitartrate", "hyclate", "nitrate",
    "trihydrate", "dihydrochloride", "medoxomil", "pivoxil", "axetil", "proxetil", "estolate", "stearate",
    "ethylsuccinate", "palmitate", "benzoate", "decanoate", "enanthate", "cypionate", "sesquihydrate", "xinafoate",
    "base", "usp", "lysine", "meglumine", "olamine", "pamoate", "embonate", "camsylate", "napsylate", "oxalate",
    "salicylate", "iodide", "aluminum", "trometamol", "tromethamine", "dimesylate", "hemihydrate", "pentahydrate",
    "heptahydrate", "isethionate", "edisylate", "teoclate", "carbonate", "oxide", "hydroxide", "bisulfate",
    "acetonide", "disoproxil", "alafenamide", "mononitrate", "dinitrate", "glycinate", "etexilate", "husk",
    "ethanolate", "hydrate",
}
SALT_WORDS |= {"and"}  # only inside combinations, checked separately


def words(s):
    return re.findall(r"[a-z0-9]+", s.lower())


def is_single(term, base):
    w, b = words(term), words(base)
    if "and" in w or not b:
        return False
    if w[:len(b)] == b:
        rest = w[len(b):]
    elif w[-len(b):] == b:  # 'sodium valproate' style
        rest = w[:-len(b)]
    else:
        return False
    return all(x in SALT_WORDS for x in rest)  # digits (doses) in the rest fail here too


def is_combo(term, bases):
    """Every ingredient base appears, the rest are salt words or 'and'."""
    t = " " + " ".join(words(term)) + " "
    rest = t
    for b in bases:
        bb = " " + " ".join(words(b)) + " "
        if bb not in rest:
            return False
        rest = rest.replace(bb, " ", 1)
    return all(x in SALT_WORDS for x in rest.split()) and not any(ch.isdigit() for ch in term)


def find_us_name(us_base):
    """(name_us, label_count, alternatives, reason)."""
    bases = [b.strip() for b in re.split(r"\s+and\s+|\s*\+\s*", us_base) if b.strip()]
    probe = max(bases, key=len)
    terms = count_terms(f'openfda.generic_name:"{probe}"', limit=1000)
    if len(bases) == 1:
        cands = [(t, c) for t, c in terms if is_single(t, bases[0])]
    else:
        cands = [(t, c) for t, c in terms if is_combo(t, bases) and len(words(t)) <= sum(len(words(b)) for b in bases) + 6]
    if not cands:
        return "", 0, [], ("no openFDA generic name for this ingredient set" if terms else "no openFDA label")
    cands.sort(key=lambda x: -x[1])
    best = cands[0]
    alts = [f"{t.lower()} ({c})" for t, c in cands[1:] if c >= 2][:4]
    return best[0].lower(), best[1], alts, ""


# Hand-checked decisions (NLEM number -> (name_us or "", reason)). A different molecule is never a stand-in.
OVERRIDES = {
    "65": ("", "no US equivalent: carbimazole is not sold in the US; methimazole is a different molecule"),
    "336": ("", "no US equivalent: somatostatin is not sold in the US; octreotide is a different molecule"),
    "48": ("betamethasone valerate", "NLEM lists the valerate (topical); most common US salt is the dipropionate"),
    "334": ("valproic acid", "NLEM sodium valproate is oral; US 'valproate sodium' labels are injections, so the "
                             "oral valproic acid label (same active moiety) is used"),
}


def medicine_id(display):
    return re.sub(r"[^a-z0-9]+", "_", re.sub(r"\(.*?\)", "", display).lower()).strip("_")


def main():
    rows = list(csv.DictReader(open(DRAFT, encoding="utf-8")))
    out, ids = [], set()
    for r in rows:
        mid = medicine_id(r["name_display"])
        while mid in ids:
            mid += "_" + r["nlem_no"]
        ids.add(mid)
        name_us, n, alts, reason = "", 0, [], ""
        if r["kind"] == "drug" and r["us_base"]:
            name_us, n, alts, reason = find_us_name(r["us_base"])
        elif r["kind"] != "drug":
            reason = f"not looked up ({r['kind']})"
        review = r["needs_review"]
        note = r["note"]
        if r["nlem_no"] in OVERRIDES:
            name_us, why = OVERRIDES[r["nlem_no"]]
            review, note = "yes", (note + "; " if note else "") + "OVERRIDE: " + why
            reason = "" if name_us else why
            n = 0  # count belongs to the automatic pick, not the override
        if name_us and alts and alts[0].split(" (")[0].split()[0] == name_us.split()[0]:
            # two salt forms in use (e.g. a hydrochloride and a base); we take the most common one
            note = (note + "; " if note else "") + "other salt forms: " + ", ".join(alts)
        out.append({
            "medicine_id": mid, "nlem_no": r["nlem_no"], "nlem_name": r["medicine"], "name_in": r["name_display"],
            "us_base": r["us_base"], "name_us": name_us, "name_us_display": r["us_base"],
            "kind": r["kind"], "openfda_labels": n, "other_us_names": " | ".join(a.rsplit(" (", 1)[0] for a in alts), "needs_review": review, "note": note, "lookup_issue": reason,
        })
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    found = sum(1 for o in out if o["name_us"])
    print(f"{len(out)} rows, {sum(o['kind'] == 'drug' for o in out)} drugs, {found} with an openFDA generic name, "
          f"{sum(o['needs_review'] == 'yes' for o in out)} need review -> {OUT}")


if __name__ == "__main__":
    main()
