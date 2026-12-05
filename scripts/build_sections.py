"""Fetch one openFDA label per NLEM medicine, clean + section + chunk it, extract facts (stdlib only).

  python -X utf8 -I scripts/build_sections.py

Reads data/nlem_2022.csv + data/name_map.csv. Writes
* data/label_picks.csv              every NLEM medicine: picked label (set_id, date, Rx/OTC, route) or skip reason
* data/inputs/sections_all.jsonl    one row per chunk (fields in data/FORMAT.md)
Raw openFDA responses are cached in data/raw/openfda/ (see scripts/openfda.py).
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, INPUTS, write_jsonl  # noqa: E402
from facts import extract  # noqa: E402
from label_text import (SECTIONS, OTC_SECTIONS, RX_SECTIONS, chunk, clean, is_otc, normalize_chars,  # noqa: E402
                        pick_label, split_otc_warnings, _unit_key, units)
from openfda import STATS, labels_exact  # noqa: E402

MAX_CHARS = 1200
MIN_CHARS = 40  # shorter chunks ('Antihistamine', 'Pain reliever') have nothing to explain
LIMIT = 50      # newest labels per generic name

# NLEM route -> openFDA routes that count as the same route
ROUTE_MATCH = {
    "ORAL": ("ORAL",), "TOPICAL": ("TOPICAL", "CUTANEOUS", "TRANSDERMAL"), "OPHTHALMIC": ("OPHTHALMIC",),
    "OTIC": ("OTIC", "AURICULAR (OTIC)"), "NASAL": ("NASAL",), "RESPIRATORY (INHALATION)": ("RESPIRATORY (INHALATION)",),
    "RECTAL": ("RECTAL",), "VAGINAL": ("VAGINAL",), "SUBLINGUAL": ("SUBLINGUAL",),
}
VOCAB_STOP = {"water", "oxygen", "alcohol", "surfactant", "condom", "salt", "glucose", "dextrose", "iron", "zinc",
              "calcium", "potassium", "sodium", "magnesium", "iodine", "charcoal", "glycerin", "nicotine replacement"}


FLAGS = {  # informational; nothing is dropped. Splits prefer unflagged chunks for test/seed.
    "table": re.compile(r"\bTable \d+\b|[*†‡§¶].*[*†‡§¶]|(?:\b\w+\s+){0,3}≥|\bn\s?=\s?\d+"),
    "trial_data": re.compile(r"(?i)\b(?:clinical (?:trials?|studies)|placebo|randomi[sz]ed|incidence)\b"),
    "animal_data": re.compile(r"(?i)\b(?:rats?|mice|rabbits?|dogs?|monkeys?|animal (?:studies|reproduction))\b"),
    "refers_elsewhere": re.compile(r"(?i)\brefer to (?:the )?\w*\s*(?:prescribing information|labeling)\b"),
}


def flags(text):
    return [k for k, rx in FLAGS.items() if rx.search(text)]


def read_csv(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ingredient_count(lab):
    return len(lab.get("openfda", {}).get("substance_name", [])) or 1


def section_texts(lab):
    """{normalized section: cleaned text} for this label's type (Rx or OTC), repeats removed."""
    otc = is_otc(lab)
    out = {}
    for sec in (OTC_SECTIONS if otc else RX_SECTIONS):
        fields = SECTIONS[sec][1]
        field = next((f for f in fields if lab.get(f) and " ".join(lab[f]).strip()), None)
        if not field:
            continue
        raw = " ".join(lab[field])
        if sec == "otc_warnings":
            # keep only the parts of the Drug Facts warnings box that have no field of their own
            raw = normalize_chars(re.sub(r"\s+", " ", raw))
            keep = [p for f, p in split_otc_warnings(raw) if f is None or not lab.get(f)]
            raw = " ".join(keep)
            if not raw.strip():
                continue
        text = clean(raw, field)
        if sec == "otc_warnings":  # drop sentences already shown in the other OTC sections
            seen = [_unit_key(u) for s, t in out.items() for u in units(t)]
            text = clean(text, "", seen=seen) if seen else text
            if re.fullmatch(r"(?i)warnings?:?", text.strip()):
                continue
        if len(text) >= MIN_CHARS and text not in out.values():
            out[sec] = text
    return out


def main():
    nlem = {r["nlem_no"]: r for r in read_csv("nlem_2022.csv")}
    nmap = read_csv("name_map.csv")
    vocab = set()
    for m in nmap:
        if m["kind"] != "drug":  # vaccines, devices, blood products: names like 'copper' are not medicines
            continue
        for v in (m["name_in"], m["us_base"], m["name_us"], re.sub(r"\(.*?\)", "", m["nlem_name"])):
            v = re.sub(r"\s+", " ", v.lower()).strip()
            if v and len(v) >= 4 and "+" not in v and " and " not in v and v not in VOCAB_STOP:
                vocab.add(v)
    picks, rows, picked = [], [], []
    for m in nmap:
        n = nlem[m["nlem_no"]]
        rec = {"medicine_id": m["medicine_id"], "nlem_no": m["nlem_no"], "name_in": m["name_in"],
               "name_us": m["name_us"], "nlem_routes": n["routes"], "status": "skipped", "reason": "",
               "set_id": "", "effective_time": "", "rx_otc": "", "route": "", "brand": "", "candidates": 0,
               "sections": "", "chunks": 0}
        picks.append(rec)
        if m["kind"] != "drug":
            rec["reason"] = f"not a medicine label ({m['kind']})"
            continue
        if not m["name_us"]:
            rec["reason"] = ("combination not in openFDA" if n["is_combination"] == "yes" else "no openFDA label") + \
                (f": {m['lookup_issue']}" if m["lookup_issue"] else "")
            continue
        nroutes = [r for r in n["routes"].split(" | ") if r in ROUTE_MATCH]
        if not nroutes:
            rec["reason"] = f"injection/other route only in NLEM ({n['routes']})"
            continue
        allowed = tuple(x for r in nroutes for x in ROUTE_MATCH[r])
        want_n = len([x for x in re.split(r"\s+and\s+|,\s*", m["name_us"]) if x.strip()])
        names = [m["name_us"]] + [x for x in m["other_us_names"].split(" | ") if x]
        lab, cands, seen_any = None, [], False
        for name in names:
            labs = labels_exact(name, LIMIT)
            seen_any = seen_any or bool(labs)
            ok = [lb for lb in labs if any(r in allowed for r in lb.get("openfda", {}).get("route", []))
                  and ingredient_count(lb) == want_n]
            if ok:
                cands = ok
                lab = pick_label(ok, routes=allowed)
                break
        if not lab:
            rec["reason"] = ("route mismatch (no label for " + "/".join(nroutes) + ")") if seen_any \
                else "no openFDA label"
            continue
        o = lab.get("openfda", {})
        secs = section_texts(lab)
        rec.update(set_id=lab.get("set_id", ""), effective_time=lab.get("effective_time", ""),
                   rx_otc="OTC" if is_otc(lab) else "Rx",
                   route=next(r for r in o.get("route", []) if r in allowed), brand="; ".join(o.get("brand_name", [])),
                   candidates=len(cands), sections=" ".join(secs))
        if not secs:
            rec["reason"] = "no usable sections"
            continue
        rec["status"] = "ok"
        picked.append((m, rec, secs, lab))
        for s in o.get("substance_name", []):
            if s.lower() not in VOCAB_STOP:
                vocab.add(s.lower())
    for m, rec, secs, lab in picked:
        for sec, text in secs.items():
            parts = [p for p in chunk(text, MAX_CHARS) if len(p) >= MIN_CHARS]
            for i, p in enumerate(parts):
                rows.append({
                    "id": f"{m['medicine_id']}.{sec}.{i}", "medicine_id": m["medicine_id"], "nlem_no": m["nlem_no"],
                    "name_in": m["name_in"], "name_us": m["name_us"], "name_us_display": m["name_us_display"],
                    "set_id": rec["set_id"], "effective_time": rec["effective_time"], "rx_otc": rec["rx_otc"],
                    "route": rec["route"], "section": sec, "section_title": SECTIONS[sec][0], "chunk_index": i,
                    "n_chunks": len(parts), "text": p, "facts": extract(p, sec, sorted(vocab)), "flags": flags(p),
                })
            rec["chunks"] += len(parts)
    with open(os.path.join(DATA, "label_picks.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(picks[0]))
        w.writeheader()
        w.writerows(picks)
    n = write_jsonl(os.path.join(INPUTS, "sections_all.jsonl"), rows)
    ok = sum(r["status"] == "ok" for r in picks)
    print(f"{len(picks)} NLEM medicines, {ok} with a label, {n} chunks; live openFDA calls: {STATS['live']}")


if __name__ == "__main__":
    main()
