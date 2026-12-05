"""Pick an openFDA label, clean one section and split it into chunks (stdlib only).

Cleaning never rewrites wording: it only removes headings, section numbers, cross-references, US reporting
boilerplate, repeated sentences (openFDA often holds the full section plus its Highlights summary) and extra
whitespace, and it puts list bullets back on their own lines.

Section names: openFDA field names are mapped to one normalized set (SECTIONS below, documented in data/FORMAT.md).
"""
import re
import unicodedata

CONSUMER_ROUTES = ("ORAL", "TOPICAL", "RESPIRATORY (INHALATION)", "OPHTHALMIC", "OTIC", "NASAL", "VAGINAL",
                   "RECTAL", "SUBLINGUAL", "BUCCAL", "CUTANEOUS", "TRANSDERMAL")

# normalized section -> (display title, openFDA fields in order of preference, label type)
SECTIONS = {
    "boxed_warning": ("Boxed warning", ("boxed_warning",), "rx"),
    "uses": ("Uses", ("indications_and_usage",), "any"),
    "dosage": ("Dosage", ("dosage_and_administration",), "rx"),
    "contraindications": ("Who should not take it", ("contraindications",), "rx"),
    "warnings": ("Warnings and precautions", ("warnings_and_cautions", "warnings"), "rx"),
    "side_effects": ("Side effects", ("adverse_reactions",), "rx"),
    "pregnancy": ("Pregnancy", ("pregnancy",), "rx"),
    "children": ("Use in children", ("pediatric_use",), "rx"),
    "overdose": ("Overdose", ("overdosage",), "rx"),
    "purpose": ("Purpose", ("purpose",), "otc"),
    "directions": ("Directions", ("dosage_and_administration",), "otc"),
    "do_not_use": ("Do not use", ("do_not_use",), "otc"),
    "ask_doctor": ("Ask a doctor before use", ("ask_doctor",), "otc"),
    "ask_doctor_or_pharmacist": ("Ask a doctor or pharmacist before use", ("ask_doctor_or_pharmacist",), "otc"),
    "stop_use": ("Stop use and ask a doctor", ("stop_use",), "otc"),
    "when_using": ("When using this product", ("when_using",), "otc"),
    "pregnancy_breastfeeding": ("Pregnancy or breast-feeding", ("pregnancy_or_breast_feeding",), "otc"),
    "otc_warnings": ("Warnings", ("warnings",), "otc"),
}
RX_SECTIONS = [s for s, v in SECTIONS.items() if v[2] in ("rx", "any")]
OTC_SECTIONS = [s for s, v in SECTIONS.items() if v[2] in ("otc", "any")]
SERIOUS_SECTIONS = ("boxed_warning", "contraindications", "do_not_use")


def section_title(section):
    return SECTIONS[section][0]


def is_otc(lab):
    return "OTC" in " ".join(lab.get("openfda", {}).get("product_type", [])).upper()


def wanted_fields(lab):
    secs = OTC_SECTIONS if is_otc(lab) else RX_SECTIONS
    return [f for s in secs for f in SECTIONS[s][1][:1]]


def _norm_name(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def generic_named(lab):
    """2 = brand name is the generic name, 1 = brand contains the generic's first word, 0 = a brand name."""
    o = lab.get("openfda", {})
    gens = [_norm_name(g) for g in o.get("generic_name", [])]
    brands = [_norm_name(b) for b in o.get("brand_name", [])]
    if not brands or any(b in gens for b in brands):
        return 2
    if any(g and g.split()[0] in b.split() for g in gens for b in brands):
        return 1
    return 0


def has_bullets(lab):
    t = " ".join(" ".join(lab.get(f, [])) for f in ("warnings", "stop_use", "do_not_use", "dosage_and_administration"))
    return sum(t.count(c) for c in "•●■▪◦") >= 2


def pick_label(labels, route=None, want_sections=(), routes=None):
    """One label: single ingredient > generic-named > route (one of `routes`, or `route`, else any consumer route)
    > most of `want_sections` (default: the wanted sections for its Rx/OTC type) > bullets kept (OTC)
    > most sections > newest effective_time."""
    allowed = tuple(routes) if routes else ((route,) if route else CONSUMER_ROUTES)

    def score(lab):
        o = lab.get("openfda", {})
        single = len(o.get("substance_name", [])) <= 1
        route_ok = any(r in allowed for r in o.get("route", []))
        want = want_sections or wanted_fields(lab)
        has = sum(1 for s in want if lab.get(s))
        n = sum(1 for k, v in lab.items() if isinstance(v, list) and k != "openfda")
        return (single, generic_named(lab), route_ok, has, has_bullets(lab), n, lab.get("effective_time", ""))
    return max(labels, key=score) if labels else None


HEADING_ALIASES = {
    "warnings_and_cautions": ["warnings and precautions", "warnings and cautions"],
    "warnings": ["warnings", "warning"],
    "boxed_warning": ["boxed warning"],
    "pregnancy_or_breast_feeding": ["if pregnant or breast-feeding,", "if pregnant or breast feeding,"],
    "ask_doctor_or_pharmacist": ["ask a doctor or pharmacist before use if you are",
                                 "ask a doctor or pharmacist before use if you are taking"],
    "stop_use": ["stop use and ask a doctor if"],
    "ask_doctor": ["ask a doctor before use if you have", "ask a doctor before use if"],
    "when_using": ["when using this product"],
    "dosage_and_administration": ["directions"],
    "indications_and_usage": ["indications and usage", "indications & usage", "uses", "use"],
    "adverse_reactions": ["adverse reactions"],
    "pediatric_use": ["pediatric use"],
    "overdosage": ["overdosage"],
    "purpose": ["purposes", "purpose"],
}
_XREF = re.compile(r"\s*(?:\[\s*see [^\]]*\]|\(\s*see [^()]*(?:\([^()]*\)[^()]*)*\))", re.I)
# leftovers of references that openFDA cut: ", Contraindications, Warnings and Precautions ]" or " ]"
_XREF_TAIL = re.compile(r"(?:,\s*(?:and\s+)?[A-Z][A-Za-z ]+)*\s*\](?=[\s.,;]|$)")
_PAREN_NUM = re.compile(r"\s*\(\s*\d{1,2}(?:\.\d{1,2})*\s*\)?(?:\s*,\s*\(?\s*\d{1,2}(?:\.\d{1,2})*\s*\)?)*\s*\)")
_SECNUM = re.compile(r"(?<=\s)\d{1,2}\.\d{1,2}(?:\.\d+)?\s+(?=[A-Z])")

# US-only boilerplate with phone numbers: "To report SUSPECTED ADVERSE REACTIONS, contact ... www.fda.gov/medwatch."
_REPORT = re.compile(r"To report SUSPECTED ADVERSE REACTIONS.*?(?:medwatch\.?|1088\.)(?=\s|$)", re.I)
_REPORT2 = re.compile(r"(?:You may (?:also )?report side effects to (?:the )?FDA|Call your doctor for medical advice "
                      r"about side effects\. You may report)[^.]*?(?:1-?800-?FDA-?1088|medwatch)[^.]*\.?", re.I)
# Highlights pointer inside boxed warnings: "See full prescribing information for complete boxed warning."
_FULL_PI = re.compile(r"\s*See full prescribing information for complete boxed warning\.?", re.I)
_SEP = "\x1e"  # internal unit boundary (Highlights references), never left in output
BULLET = "•"
_BULLET_CHARS = "•●■▪◦♦►"


def strip_heading(t, section):
    """Remove a leading '2 DOSAGE AND ADMINISTRATION' / 'Warnings' style heading (only the section's own title).
    Headings that are part of the meaning in OTC Drug Facts ('Do not use', 'Stop use and ask a doctor if') stay."""
    names = [section.replace("_", " ")] + HEADING_ALIASES.get(section, [])
    if section in ("do_not_use", "stop_use", "ask_doctor", "ask_doctor_or_pharmacist", "when_using",
                   "pregnancy_or_breast_feeding"):
        return t
    for n in sorted(names, key=len, reverse=True):
        m = re.match(r"\s*(?:\d{1,2}(?:\.\d{1,2})*\.?\s+)?" + re.escape(n) + r"\b\s*:?\s*", t, re.I)
        if m and m.end() < len(t):
            return t[m.end():]
    return t


def normalize_chars(t):
    t = unicodedata.normalize("NFKC", t.replace("\xad ", "-").replace("\xad", ""))
    t = re.sub("[​-‏‪-‮⁠﻿]", "", t)  # zero-width and direction marks
    t = t.replace("‐", "-").replace("‑", "-").replace("–", "-").replace("−", "-")
    t = t.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    t = re.sub("[" + _BULLET_CHARS + "-]", BULLET, t)  # U+F0xx: Wingdings/Symbol bullet glyphs
    return t


_AFTER_LIST = (r"(?:These|This|If|Do not|Ask|Stop|Keep|When|In case|Seek|Call|Consult|Allergy alert|Liver warning|"
               r"Stomach bleeding warning|Overdose warning|Sore throat warning|Reye's syndrome|Discontinue|Get medical)\b")


def mark_bullets(t):
    """Put each bullet item on its own line. Hyphen bullets (' - item') count only when a section uses 2+ of them
    between words, so ranges like '2 - 3 days' are untouched."""
    if len(re.findall(r"(?<=[A-Za-z.,;:)])\s+-\s+(?=[a-z])", t)) >= 2 and BULLET not in t:
        t = re.sub(r"(?<=[A-Za-z.,;:)])\s+-\s+(?=[a-z])", f" {BULLET} ", t)
    t = re.sub(r"\s*" + BULLET + r"\s*", "\n" + BULLET + " ", t)
    t = re.sub(r"\n" + BULLET + r" (?=\n|$)", "", t).strip()
    if BULLET in t:
        # a new sentence after the last bullet item has no full stop before it: 'is present These could be ...'
        t = re.sub(r"(?<=[a-z0-9)]) (?=" + _AFTER_LIST + r")", "\n", t)
    return t


def _unit_key(u):
    return re.sub(r"[^a-z0-9]+", " ", u.lower()).strip()


_SPLIT = re.compile(r"(?<=[.;:!?])\s+(?=[A-Z(\"])|" + _SEP + r"|\n")


def units(text):
    """Sentence / bullet / Highlights-item pieces (each keeps its own bullet mark)."""
    return [u.strip() for u in _SPLIT.split(text) if u.strip(" " + _SEP)]


def dedupe_units(us, seen=None):
    """Drop a piece whose words already appear in a kept piece (Highlights repeats the full section); when a later
    piece contains an earlier short one, keep the later, fuller piece. `seen` holds keys from other sections."""
    kept = []
    seen = seen if seen is not None else []
    for u in us:
        k = _unit_key(u)
        if len(k) < 3:
            kept.append(u)
            continue
        if any(k == s or (len(k) >= 15 and f" {k} " in f" {s} ") for s in seen):
            continue
        heading = u.isupper()  # an all-caps title repeated from an earlier line ('BLEEDING RISK')
        if any(k == _unit_key(x) or ((len(k) >= 15 or heading) and f" {k} " in f" {_unit_key(x)} ") for x in kept):
            continue
        kept = [x for x in kept if not (len(_unit_key(x)) >= 15 and f" {_unit_key(x)} " in f" {k} ")]
        kept.append(u)
    return kept


def join_units(us):
    """Bullet items and the first sentence after a list go on new lines; other sentences join with a space."""
    out, prev_bullet = "", False
    for u in us:
        if not out:
            out = u
        elif u.startswith(BULLET) or prev_bullet:
            out += "\n" + u
        else:
            out += " " + u
        prev_bullet = u.startswith(BULLET)
    return out


def clean(text, section="", seen=None):
    """Clean one openFDA field. `seen` (list of unit keys) lets a caller drop pieces repeated from other sections."""
    t = normalize_chars(text)
    t = re.sub(r"[ \t\r\n]+", " ", t).strip()
    t = strip_heading(t, section)
    t = _XREF.sub("", t)
    t = _XREF_TAIL.sub("", t)
    t = re.sub(r"^[,;.]\s*", "", t)
    t = _PAREN_NUM.sub(" " + _SEP + " ", t)
    t = _SECNUM.sub("", t)
    t = _REPORT.sub(" ", t)
    t = _REPORT2.sub(" ", t)
    t = _FULL_PI.sub(" " + _SEP + " ", t)
    t = re.sub(r"\s+([.,;:])", r"\1", t)
    t = re.sub(r"\(\s+", "(", t)
    t = re.sub(r"\s+\)", ")", t)
    t = re.sub(r"[ ]{2,}", " ", t).strip()
    t = mark_bullets(t)
    us = dedupe_units(units(t), seen)
    t = join_units(us)
    t = re.sub(r"[ ]{2,}", " ", t)
    t = re.sub(r" ([.,;:])", r"\1", t)
    return t.strip(" " + _SEP)


# OTC "warnings" usually holds the whole Drug Facts warnings box. These sub-headings start pieces that have their
# own openFDA fields; the pipeline drops a piece when its field exists, so the text is not repeated.
OTC_SUBHEADINGS = [
    ("do_not_use", r"Do not use\b"),
    ("ask_doctor_or_pharmacist", r"Ask a doctor or pharmacist before use\b"),
    ("ask_doctor", r"Ask a doctor before use\b"),
    ("when_using", r"When using this product\b"),
    ("stop_use", r"Stop use and ask a doctor\b"),
    ("pregnancy_or_breast_feeding", r"If pregnant or breast[- ]feeding\b"),
]


def split_otc_warnings(text):
    """[(field or None, piece)]: the OTC warnings text cut at Drug Facts sub-headings."""
    pat = re.compile("(" + "|".join(p for _, p in OTC_SUBHEADINGS) + ")", re.I)
    pieces, last, field = [], 0, None
    for m in pat.finditer(text):
        if m.start() > last:
            pieces.append((field, text[last:m.start()]))
        field = next(f for f, p in OTC_SUBHEADINGS if re.match(p, m.group(0), re.I))
        last = m.start()
    pieces.append((field, text[last:]))
    return [(f, p.strip()) for f, p in pieces if p.strip()]


def chunk(text, max_chars=1200):
    """Split on sentence/bullet boundaries into chunks of at most max_chars, sized evenly (no tiny last chunk).
    A single piece longer than max_chars is split at ', ' / '; ' boundaries as a last resort."""
    parts = []
    for u in units(text):
        while len(u) > max_chars:
            cut = max(u.rfind("; ", 0, max_chars), u.rfind(", ", 0, max_chars))
            if cut < max_chars // 3:
                cut = u.rfind(" ", 0, max_chars)
            parts.append(u[:cut + 1].strip())
            u = u[cut + 1:].strip()
        parts.append(u)
    total = len(join_units(parts))
    if total <= max_chars:
        return [join_units(parts)] if parts else []
    n = -(-total // max_chars)
    target = total / n
    out, cur = [], []
    for p in parts:
        cand = join_units(cur + [p])
        if cur and (len(cand) > max_chars or (len(join_units(cur)) >= target and len(out) < n - 1)):
            out.append(join_units(cur))
            cur = [p]
        else:
            cur.append(p)
    if cur:
        out.append(join_units(cur))
    return out
