"""Parse India's National List of Essential Medicines 2022 (NLEM 2022) into data/nlem_2022.csv (stdlib only).

  pdftotext -raw data/raw/nlem/nlem2022_list.pdf data/raw/nlem/nlem2022_list_raw.txt   (poppler; ships with Git for Windows)
  python -X utf8 -I scripts/nlem.py

Two passes over the text, cross-checked:
1. the official "Alphabetical List of Medicines in NLEM 2022" (384 numbered medicines) gives the canonical list;
2. the therapeutic-section tables give, per entry, level of healthcare, dosage forms/strengths and section.
Every table entry must match one alphabetical name (rules + a small hand-checked alias table below); the script
fails loudly if any entry or alphabetical name is left unmatched, so nothing is silently dropped.
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, RAW  # noqa: E402

SRC = os.path.join(RAW, "nlem", "nlem2022_list_raw.txt")
OUT = os.path.join(DATA, "nlem_2022.csv")
N_MEDICINES = 384

NUM = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){1,3})\s*-?\s*(.*)$")
LEVEL = re.compile(r"(?:^|\s)(P\s*,\s*S\s*,\s*T|S\s*,\s*T|P\s*,\s*S|P|S|T)(?=\s|$)")
FORM_START = re.compile(
    r"^(Tablet|Capsule|Injection|Oral|Powder|Cream|Ointment|Gel|Lotion|Eye|Ear|Nasal|Inhal|Suppositor|Solution|"
    r"Suspension|Syrup|Dry|Spray|Patch|Sachet|Granule|Lozenge|Pessar|Vaginal|Infusion|Emulsion|Paint|Shampoo|Soap|"
    r"Dusting|Respirator|MDI|DPI|Rotacap|Transdermal|Implant|Intra|As licensed|Liquid|Chewable|Dispersible|"
    r"Effervescent|Modified|Sustained|Extended|Prolonged|Delayed|Enteric|Film|Mouth|Gargle|Topical|Rectal|Enema|"
    r"Sublingual|Jelly|Medicinal|Prefilled|Lyophil|Concentrate|Each|Bulk|Gas|Pen|Cartridge|Vial|Kit|Dental|Buccal|"
    r"Ophthalmic|Water|Ready|Gum|Cutaneous|Gas|Medicated|Metered|Dose|Pre-filled|Inj|Tab|Cap|\d)", re.I)
HEADER_JUNK = {"medicine", "level of", "healthcare", "dosage form(s) and strength(s)", "level of healthcare",
               "medicine level of", "level of healthcare dosage form(s) and strength(s)"}


def norm(s):
    s = s.lower().replace("*", "").replace("’", "'")
    s = re.sub(r"\(([a-c])\)", " ", s)          # (A) (B) (C) ingredient markers
    s = s.replace("sulphate", "sulfate")
    s = re.sub(r"[^a-z0-9+]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_loose(s):
    """norm() without bracketed synonyms: 'Phytomenadione(Vitamin K1)' -> 'phytomenadione'."""
    s = re.sub(r"\((?![a-cA-C]\))[^()]*\)", " ", s)
    return norm(s)


def route_of(form, top_section=""):
    """Route for one dosage form; bare 'Drops'/'Ointment' get their route from the NLEM section (21 eye, 16 ENT)."""
    f = form.lower()
    if top_section == "21" and re.search(r"drop|ointment|gel|solution", f):
        return "OPHTHALMIC"
    if top_section == "16" and re.search(r"^drops", f):
        return "OTIC"
    if re.search(r"eye|ophthalm", f):
        return "OPHTHALMIC"
    if re.search(r"\bear\b|otic", f):
        return "OTIC"
    if re.search(r"nasal", f):
        return "NASAL"
    if re.search(r"inhal|respirator|\bmdi\b|\bdpi\b|rotacap|nebuli|metered dose", f):
        return "RESPIRATORY (INHALATION)"
    if re.search(r"inject|infusion|intravenous|\bi\.?v\b|vial|ampoule|prefilled|pre-filled|cartridge|\bpen\b|lyophil",
                 f):
        return "INJECTION"
    if re.search(r"suppositor|rectal|enema", f):
        return "RECTAL"
    if re.search(r"vaginal|pessar", f):
        return "VAGINAL"
    if re.search(r"sublingual", f):
        return "SUBLINGUAL"
    if re.search(r"cream|ointment|\bgel\b|lotion|paint|shampoo|soap|dusting|topical|transdermal|patch|jelly"
                 r"|external|local application|cutaneous", f):
        return "TOPICAL"
    if re.search(r"tablet|capsule|oral|syrup|suspension|sachet|granule|lozenge|dispersible|chewable|mouth|gargle|"
                 r"drops|\btab\b|\bcap\b", f):
        return "ORAL"
    if re.search(r"\bgas\b|medicinal", f):
        return "INHALATION GAS"
    if re.search(r"^solution [\d.]+ ?%|^solution \d.*%|crystals for topical|concentrate", f):
        return "TOPICAL"
    if re.search(r"as licensed|^contains|condom|iud", f):
        return "AS LICENSED"
    return "OTHER"


def read_lines():
    with open(SRC, encoding="utf-8") as f:
        return [ln.rstrip() for ln in f.read().replace("\f", "\n").split("\n")]


def alpha_start(lines):
    return next(i for i, ln in enumerate(lines) if ln.strip() == "Alphabetical List of Medicines in NLEM 2022")


def alphabetical(lines):
    """[(no, name)] from the 'Alphabetical List of Medicines in NLEM 2022'. Sub-items 'a) ...' are kept in the name."""
    out = []
    for ln in lines[alpha_start(lines):]:
        s = ln.strip()
        m = re.match(r"^(\d{1,3})\.\s+(.+)$", s)
        if m and int(m.group(1)) == len(out) + 1:
            out.append([int(m.group(1)), m.group(2).strip(), []])
        elif out and re.match(r"^[a-e]\)\s+\S", s):
            out[-1][2].append(s[3:].strip())
        if len(out) == N_MEDICINES and not re.match(r"^[a-e]\)", s) and not m:
            break
    return out


def toc_titles(lines):
    titles = {}
    for ln in lines[:45]:
        m = re.match(r"^Section (\d{1,2}) (.+?)\.{3,}", ln)
        if m:
            titles[m.group(1)] = m.group(2).strip()
    # titles that wrap onto two lines in the table of contents
    titles["2"] = ("Analgesics, Antipyretics, Non-steroidal Anti-inflammatory Drugs (NSAIDs), Medicines used to "
                   "treat Gout and Disease Modifying Agents used in Rheumatoid Disorders")
    titles["4"] = "Antidotes and Other Substances used in Management of Poisonings/Envenomation"
    titles["7"] = "Anti-cancer agents including Immunosuppressives and Medicines used in Palliative Care"
    titles["25"] = "Solutions correcting Water, Electrolyte disturbances and Acid-base disturbances"
    return titles


def stop_line(s):
    return (bool(NUM.match(s)) or s.lower() in HEADER_JUNK or s.startswith("*") or s.startswith("Section")
            or bool(re.match(r"^[A-C]\.\s*Section", s)))


def table_entries(lines):
    """Walk the section tables; return [{num, name, level, forms[], subsection}]."""
    body = lines[45:alpha_start(lines)]
    entries, subs = [], {}
    i, cur, in_note = 0, None, False
    while i < len(body):
        s = body[i].strip()
        i += 1
        if not s:
            continue
        m = NUM.match(s)
        if m and not re.match(r"^\d+(\.\d+)*\s*(mg|mcg|g|ml|iu|%|units?)\b", s, re.I):
            num, rest = m.group(1), m.group(2).strip()
            text, j = rest, i
            lvl = LEVEL.search(" " + text + " ") if text else None
            # an entry has a level-of-care token (P,S,T ...) before any form line or the next numbered line
            while not lvl and j < len(body) and j < i + 6:
                nxt = body[j].strip()
                if not nxt:
                    j += 1
                    continue
                # the level token always comes before the forms, so only numbered lines, table headers and
                # footnotes end the name; bare '*' markers belong to the name
                if re.fullmatch(r"\*+", nxt):
                    j += 1
                    continue
                if stop_line(nxt):
                    break
                text = (text + " " + nxt).strip()
                j += 1
                lvl = LEVEL.search(" " + text + " ")
            if lvl:
                pos = lvl.start(1) - 1  # offset of the " " we prepended
                name = text[:max(pos, 0)].strip()
                tail = text[lvl.end() - 1:].strip()
                parent = num.rsplit(".", 1)[0]
                cur = {"num": num, "name": name, "level": re.sub(r"\s", "", lvl.group(1)), "forms": [],
                       "subsection": subs.get(parent, "")}
                if tail:
                    cur["forms"].append(tail)
                entries.append(cur)
                i, in_note = j, False
            else:
                subs[num] = rest.strip(" -")
                cur, in_note = None, False
            continue
        if s.startswith("*") or re.match(r"^[A-C]\.\s*Section", s):
            in_note, cur = True, None
            continue
        if s.lower() in HEADER_JUNK or re.match(r"^Section \d", s):
            in_note, cur = False, None
            m2 = re.match(r"^Section (\d{1,2}(?:\.\d{1,2})+)\s*-?\s*(.*)$", s)
            if m2 and m2.group(2):
                subs[m2.group(1)] = m2.group(2).strip(" -")
            continue
        if in_note or cur is None:
            continue
        cur["forms"].append(s)
    return entries, subs


def merge_forms(forms):
    """Join wrapped form lines: a line that does not start like a new form continues the previous one."""
    out = []
    for f in forms:
        if out and (not FORM_START.match(f) or re.match(r"^[\d(+]", f) or out[-1].rstrip().endswith(("+", "-", "/"))):
            out[-1] = out[-1] + " " + f
        else:
            out.append(f)
    return [re.sub(r"\s+", " ", f).strip() for f in out]


# Table spellings that differ from the alphabetical list (hand-checked against the PDF): table -> alphabetical.
ALIASES = {
    "tenofovir disproxil fumarate + lamivudine": "Tenofovir (A) + Lamivudine (B)",
    "tenofovir disproxil fumarate + lamivudine + dolutegravir": "Tenofovir (A) + Lamivudine (B) + Dolutegravir (C)",
    "tenofovir disproxil fumarate + lamivudine + efavirenz": "Tenofovir (A) + Lamivudine (B) + Efavirenz (C)",
    "irinotecan hcl trihydrate": "Irinotecan HCI Trihydrate",
    "ferrous salt + folic acid": "Ferrous Salts (A) + Folic Acid (B)",
    "hydroxocobalamin": "Hydroxocobalamine",
    "hyoscine butyl bromide": "Hyoscine butylbromide",
    "budesonide + formoterol": "Budesonide (A) +Formoterol (B)",
}


def match_name(name, canon):
    """Index of the alphabetical name this table entry refers to, or None."""
    if norm(name) in ALIASES:
        return canon.index(ALIASES[norm(name)])
    n, nl = norm(name), norm_loose(name)
    if not n:
        return None
    for k, c in enumerate(canon):
        if n in (norm(c), norm_loose(c)) or nl in (norm(c), norm_loose(c)):
            return k
    for k, c in enumerate(canon):  # one name is the other plus extra words (salt, synonym)
        cl = norm_loose(c)
        if cl and "+" not in nl + cl and (cl.startswith(nl + " ") or nl.startswith(cl + " ")):
            return k
    return None


def parse():
    lines = read_lines()
    alpha = alphabetical(lines)
    assert len(alpha) == N_MEDICINES, len(alpha)
    canon = [a[1] for a in alpha]
    titles = toc_titles(lines)
    entries, _ = table_entries(lines)
    rows = {k: {"forms": [], "sections": [], "levels": set(), "nums": [], "routes": set()} for k in range(len(canon))}
    unmatched = []
    for e in entries:
        k = match_name(e["name"], canon)
        if k is None:
            unmatched.append(e)
            continue
        r = rows[k]
        r["nums"].append(e["num"])
        top = e["num"].split(".")[0]
        sec = f"{top} {titles.get(top, '')}".strip()
        if e["subsection"]:
            sec += " > " + e["subsection"]
        if sec not in r["sections"]:
            r["sections"].append(sec)
        r["levels"].add(e["level"])
        for f in merge_forms(e["forms"]):
            r["routes"].add(route_of(f, top))
            if f not in r["forms"]:
                r["forms"].append(f)
    return alpha, rows, entries, unmatched


def main():
    alpha, rows, entries, unmatched = parse()
    for e in unmatched:
        print("UNMATCHED table entry:", e["num"], repr(e["name"]), e["forms"][:2])
    missing = [alpha[k][1] for k, r in rows.items() if not r["nums"]]
    for c in missing:
        print("NO TABLE ENTRY for alphabetical name:", c)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["nlem_no", "medicine", "variants", "is_combination", "dosage_forms", "routes", "level_of_care",
                    "therapeutic_sections", "section_numbers"])
        for k, (no, name, variants) in enumerate(alpha):
            r = rows[k]
            routes = sorted(r["routes"])
            if len(routes) > 1 and "OTHER" in routes:
                routes.remove("OTHER")
            w.writerow([no, name, " | ".join(variants), "yes" if "+" in name else "no", " | ".join(r["forms"]),
                        " | ".join(routes), " | ".join(sorted(r["levels"])), " | ".join(r["sections"]),
                        " | ".join(r["nums"])])
    print(f"{len(alpha)} medicines, {len(entries)} table entries, {len(unmatched)} unmatched entries, "
          f"{len(missing)} names without entry -> {OUT}")
    return 1 if unmatched or missing else 0


if __name__ == "__main__":
    sys.exit(main())
