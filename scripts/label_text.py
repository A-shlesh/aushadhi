"""Pick an openFDA label, clean one section and split it into chunks (stdlib only).

Draft from Phase 0 (used for the smoke test and the Adaption test files). Phase 1 builds the full
pipeline on these helpers. Cleaning never rewrites wording: it only removes headings, section numbers,
cross-references and extra whitespace.
"""
import re

CONSUMER_ROUTES = ("ORAL", "TOPICAL", "RESPIRATORY (INHALATION)", "OPHTHALMIC", "OTIC", "NASAL", "VAGINAL",
                   "RECTAL", "SUBLINGUAL", "BUCCAL", "CUTANEOUS")


def pick_label(labels, route=None, want_sections=()):
    """One label: single ingredient, preferred route, most of `want_sections`, then most sections, then newest."""
    def score(lab):
        o = lab.get("openfda", {})
        single = len(o.get("substance_name", [])) <= 1
        routes = o.get("route", [])
        route_ok = (route in routes) if route else any(r in CONSUMER_ROUTES for r in routes)
        has = sum(1 for s in want_sections if lab.get(s))
        n = sum(1 for k, v in lab.items() if isinstance(v, list) and k != "openfda")
        return (single, route_ok, has, n, lab.get("effective_time", ""))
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
}
_XREF = re.compile(r"\s*(?:\[\s*see [^\]]*\]|\(\s*see [^()]*(?:\([^()]*\)[^()]*)*\))", re.I)
# leftovers of references that openFDA cut: ", Contraindications, Warnings and Precautions ]" or " ]"
_XREF_TAIL = re.compile(r"(?:,\s*(?:and\s+)?[A-Z][A-Za-z ]+)*\s*\](?=[\s.,;]|$)")
_PAREN_NUM = re.compile(r"\s*\(\s*\d{1,2}(?:\.\d{1,2})*(?:\s*,\s*\d{1,2}(?:\.\d{1,2})*)*\s*\)")
_SECNUM = re.compile(r"(?<=\s)\d{1,2}\.\d{1,2}(?:\.\d+)?\s+(?=[A-Z])")

# US-only boilerplate with phone numbers: "To report SUSPECTED ADVERSE REACTIONS, contact ... www.fda.gov/medwatch."
_REPORT = re.compile(r"To report SUSPECTED ADVERSE REACTIONS.*?(?:medwatch\.?|1088\.)(?=\s|$)", re.I)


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


def clean(text, section=""):
    t = re.sub(r"\s+", " ", text).strip()
    t = strip_heading(t, section)
    t = _XREF.sub("", t)
    t = _XREF_TAIL.sub("", t)
    t = re.sub(r"^[,;.]\s*", "", t)
    t = _PAREN_NUM.sub("", t)
    t = _SECNUM.sub("", t)
    t = _REPORT.sub(" ", t)
    t = re.sub(r"\s+([.,;:])", r"\1", t)
    return re.sub(r"\s{2,}", " ", t).strip()


_SPLIT = re.compile(r"(?<=[.;:!?])\s+(?=[A-Z•●\-(])|\s+(?=[•●]\s)")


def chunk(text, max_chars=1200):
    """Split on sentence/bullet boundaries into chunks of at most max_chars (a longer single sentence stays whole)."""
    parts = [p.strip() for p in _SPLIT.split(text) if p.strip()]
    out, cur = [], ""
    for p in parts:
        if cur and len(cur) + 1 + len(p) > max_chars:
            out.append(cur)
            cur = p
        else:
            cur = (cur + " " + p).strip()
    if cur:
        out.append(cur)
    return out
