"""Extract checkable facts from one cleaned label chunk, by rules only (stdlib only).

facts = {
  "numbers":    every number a faithful explanation may use (strings as written, commas removed: "4000", "0.5"),
  "quantities": [{"text", "values", "unit", "kind"}]  numbers tied to a unit; these must survive in the output,
  "max_dose":   ["do not take more than 6 caplets in 24 hours", ...]  maximum-dose / do-not-exceed phrases,
  "frequency":  ["twice daily", "every 4 to 6 hours", ...]  how often (with and without digits),
  "medicines":  medicine names found in the text (lowercase, from the vocabulary passed in),
  "serious":    true for boxed warnings / contraindications / Do not use, or when the text names a deadly risk,
  "key_phrases": serious-risk phrases (lowercase) a warning explanation must keep,
}
Excluded from numbers: phone numbers, section references ("(5.1)", "Section 2.3"), receptor/enzyme/class names
("beta 2", "5-HT3", "CYP3A4", "H2", "COX-2", "type 2 diabetes"), and superscript markers like "m 2" in mL/min/1.73 m2.
"""
import re

NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
                "ten": 10, "eleven": 11, "twelve": 12, "fourteen": 14, "fifteen": 15, "twenty": 20, "thirty": 30,
                "half": 0.5}
NUM = r"(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?|\.\d+)"
NUMW = r"(?:" + NUM + "|" + "|".join(sorted(NUMBER_WORDS, key=len, reverse=True)) + r")"

# unit -> kind; longest first in the regex
UNITS = {
    "mg/kg/day": "dose_per_weight", "mg/kg/dose": "dose_per_weight", "mg/kg": "dose_per_weight",
    "mcg/kg/min": "dose_per_weight", "mcg/kg": "dose_per_weight", "mg/m2": "dose_per_area", "mg/m 2": "dose_per_area",
    "mg/day": "dose_per_day", "mcg/day": "dose_per_day", "g/day": "dose_per_day",
    "mg/mL": "concentration", "mg/5 mL": "concentration", "mcg/mL": "concentration", "mg/dL": "lab", "mmol/L": "lab",
    "mmol/Liter": "lab", "mEq/L": "lab", "mL/min/1.73 m2": "lab", "mL/min/1.73 m 2": "lab", "mL/min": "lab",
    "mcg/dose": "dose", "mcg/actuation": "dose", "IU/mL": "concentration", "units/kg": "dose_per_weight",
    "mg": "dose", "mcg": "dose", "µg": "dose", "g": "dose", "mL": "volume", "L": "volume", "IU": "dose",
    "units": "dose", "unit": "dose", "mEq": "dose", "mmol": "dose", "%": "percent", "kg": "weight", "lbs": "weight",
    "lb": "weight", "pounds": "weight", "cm": "length", "mm Hg": "lab", "mmHg": "lab", "beats per minute": "lab",
    "tablets": "count", "tablet": "count", "caplets": "count", "caplet": "count", "capsules": "count",
    "capsule": "count", "softgels": "count", "softgel": "count", "packets": "count", "packet": "count",
    "puffs": "count", "puff": "count", "inhalations": "count", "inhalation": "count", "sprays": "count",
    "spray": "count", "drops": "count", "drop": "count", "teaspoons": "count", "teaspoonful": "count",
    "teaspoon": "count", "tablespoons": "count", "tablespoon": "count", "lozenges": "count", "lozenge": "count",
    "pieces": "count", "piece": "count", "patches": "count", "patch": "count", "applications": "count",
    "doses": "count", "dose": "count", "drinks": "count", "drink": "count", "chewables": "count",
    "times a day": "frequency", "times daily": "frequency", "times per day": "frequency", "times a week": "frequency",
    "times": "frequency", "hours": "time", "hour": "time", "hrs": "time", "minutes": "time", "minute": "time",
    "min": "time", "days": "time", "day": "time", "weeks": "time", "week": "time", "months": "age_or_time",
    "month": "age_or_time", "years": "age_or_time", "year": "age_or_time",
}
_UNIT_RE = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))
# 4 to 6 hours / 4-6 hours / 2 or 3 times / between 2 and 5 mg
RANGE = re.compile(r"(?<![\w.])(" + NUMW + r")\s*(?:to|-|–|or|and)\s*(" + NUMW + r")\s*(?:\(\d+\)\s*)?(" + _UNIT_RE
                   + r")(?![A-Za-z])", re.I)
SINGLE = re.compile(r"(?<![\w.])(" + NUMW + r")(?:\s*\((\d+(?:\.\d+)?)\))?\s*(?:-\s*)?(" + _UNIT_RE
                    + r")(?![A-Za-z])", re.I)
WORD_FREQ = re.compile(r"\b(once|twice|three times|four times)\s+(?:a\s+|per\s+|each\s+)?(daily|day|week|weekly|month"
                       r"|monthly|hour)\b|\bevery\s+(other\s+day|day|morning|night|evening|week|month|" + NUMW +
                       r"\s*(?:to\s*" + NUMW + r"\s*)?(?:hours?|days?|weeks?|months?|minutes?))|\b(once|twice) daily\b"
                       r"|\b(at bedtime|daily|per day|a day)\b", re.I)
MAX_DOSE = re.compile(
    r"\b(?:do not (?:take|use|give|exceed|chew|apply)\s+more than|do not exceed|not to exceed|should not exceed|"
    r"must not exceed|no more than|not more than|maximum (?:recommended )?(?:daily |single |total )?(?:dose|dosage|"
    r"amount)|up to a maximum of|max(?:imum)? of|exceed(?:ing)? the recommended dose|more than \d[^.;\n]{0,40}"
    r"in 24 hours)[^.;\n]{0,110}", re.I)

PHONE = re.compile(r"(?:\b1[-. ]?)?(?:\(\d{3}\)\s*|\b\d{3}[-. ])\d{3}[-. ]\d{4}\b|\b1-800-[A-Z0-9-]{4,}\b", re.I)
SECTION_REF = re.compile(r"\(\s*\d{1,2}(?:\.\d{1,2})+\s*\)|(?i:\bsections?\s+\d{1,2}(?:\.\d{1,2})*)|"
                         r"(?<![\d.])\d{1,2}\.\d{1,2}(?:\.\d{1,2})?(?=\s+[A-Z][a-z]+\s+[A-Z])")
NOT_NUMBERS = re.compile(
    r"(?i:\b(?:beta|alpha)[\s-]?\d\b)|[βα][\s-]?\d\b|\b5[\s-]?HT\s?\d[A-Z]?\b|\bCYP\s?\d[A-Z]\d{0,2}\b|"
    r"\bUGT\s?\d[A-Z]\d\b|\b(?:H|COX|HER|SGLT|DPP|GLP|PDE|IL|HMG|CD|P2Y|VEGFR?|ACE|AT|D|M)[\s-]?\d{1,2}\b|"
    r"(?i:\btype\s+(?:1|2|I|II)\b)|(?i:\bclass\s+(?:I{1,3}|IV|\d)[A-C]?\b)|(?i:\b(?:grade|stage|phase)\s+\d\b)|"
    r"(?<!/)\bm\s?2\b|(?<!/)m²|(?i:\b[np]\s?[=<>≤≥]\s?\d[\d.]*)|(?i:\b(?:study|trial|table|figure)\s+\d+\b)|"
    r"\b\d{1,2}-(?=(?:amino|hydroxy|fluoro|methyl|chloro|nitro|keto|deoxy|mercapto|oxo)\w)|(?i:\bvitamin\s+[A-Z]\d{0,2}\b)|(?i:\bfactor\s+[IVX]+a?\b)|\bHbA1c\b|\bCOVID-19\b|"
    r"\bSARS-CoV-2\b|(?i:\blog\s?10\b)|\b[A-Z]{2,5}-\d{1,4}\b|\bHHV-\d\b|\bHPV\s?\d+\b|(?i:\bomega-\d\b)")

SERIOUS_TERMS = [
    r"death", r"deaths", r"fatal", r"life[- ]threatening", r"suicid\w*", r"lactic acidosis", r"liver (?:damage|failure|"
    r"injury|problems)", r"hepatotoxicity", r"hepatic failure", r"severe liver damage", r"anaphyla\w+",
    r"serious (?:allergic|skin|infections?|bleeding|heart|cardiovascular|gastrointestinal)\s?\w*",
    r"stomach bleeding", r"bleeding", r"birth defects", r"fetal (?:harm|toxicity|death)", r"embryo-fetal toxicity",
    r"heart attack", r"stroke", r"myocardial infarction", r"cardiac arrest", r"respiratory depression",
    r"addiction", r"abuse", r"misuse", r"dependence", r"seizures?", r"coma", r"overdose", r"agranulocytosis",
    r"aplastic anemia", r"stevens-johnson syndrome", r"toxic epidermal necrolysis", r"reye'?s syndrome",
    r"hypersensitivity", r"allergic reaction", r"angioedema", r"pregnan\w+", r"neonatal opioid withdrawal syndrome",
    r"qt prolongation", r"torsades de pointes", r"arrhythmias?", r"hypoglycemia", r"kidney (?:damage|failure|"
    r"problems)", r"renal (?:failure|impairment)", r"tendon rupture", r"tendinitis", r"myasthenia gravis",
    r"peripheral neuropathy", r"bone marrow suppression", r"neutropenia", r"increased mortality",
    r"dementia-related psychosis", r"monoamine oxidase inhibitors?|maois?", r"alcohol", r"do not use",
    r"contraindicated",
]
SERIOUS_RE = re.compile(r"\b(?:" + "|".join(SERIOUS_TERMS) + r")\b", re.I)
DEADLY = re.compile(r"\b(?:death|deaths|fatal|life[- ]threatening)\b", re.I)


def _num(s):
    s = s.lower()
    if s in NUMBER_WORDS:
        v = NUMBER_WORDS[s]
        return str(v)
    s = s.replace(",", "")
    if s.startswith("."):
        s = "0" + s
    return s


def mask(text):
    """Blank out spans whose digits are not facts (keeps string length, so offsets stay valid)."""
    def blank(m):
        return re.sub(r"\d", "#", m.group(0))
    t = PHONE.sub(blank, text)
    t = SECTION_REF.sub(blank, t)
    t = NOT_NUMBERS.sub(blank, t)
    return t


def _unit_norm(u):
    u = re.sub(r"\s+", " ", u.strip())
    low = u.lower()
    for k in UNITS:
        if k.lower() == low:
            return k
    return u


_VOCAB_CACHE = {}


def _vocab_re(vocab):
    if vocab not in _VOCAB_CACHE:
        alt = "|".join(re.escape(v) for v in sorted({v for v in vocab if v}, key=len, reverse=True))
        _VOCAB_CACHE[vocab] = re.compile(r"(?<![a-z])(" + alt + r")(?![a-z])")
    return _VOCAB_CACHE[vocab]


def extract(text, section="", vocab=()):
    t = mask(text)
    quantities, spans = [], []
    for m in RANGE.finditer(t):
        unit = _unit_norm(m.group(3))
        quantities.append({"text": text[m.start():m.end()], "values": [_num(m.group(1)), _num(m.group(2))],
                           "unit": unit, "kind": UNITS.get(unit, "other")})
        spans.append((m.start(), m.end()))
    for m in SINGLE.finditer(t):
        if any(a <= m.start() < b for a, b in spans):
            continue
        unit = _unit_norm(m.group(3))
        vals = [_num(m.group(1))]
        if m.group(2):  # 'one (1) packet'
            vals.append(_num(m.group(2)))
        vals = list(dict.fromkeys(vals))
        quantities.append({"text": text[m.start():m.end()], "values": vals, "unit": unit,
                           "kind": UNITS.get(unit, "other")})
    for q in quantities:  # 'years' after age words is an age
        if q["unit"] in ("years", "year", "months", "month"):
            i = text.find(q["text"])
            ctx = text[max(0, i - 30): i + len(q["text"]) + 15].lower()
            q["kind"] = "age" if re.search(r"\bage[ds]?\b|\bold\b|child|adult|infant|pediatric|adolescent|"
                                           r"younger than|older than", ctx) else "time"
    seen_q = set()
    quantities = [q for q in quantities if not (q["text"] in seen_q or seen_q.add(q["text"]))]
    # 'numbers' is the allowed set: digits inside units (the 5 in 'mg/5 mL', the 2 in 'mg/m 2') stay allowed
    numbers = sorted({_num(x) for x in re.findall(NUM, t)} | {v for q in quantities for v in q["values"]},
                     key=lambda x: float(x) if re.fullmatch(r"\d+(?:\.\d+)?", x) else 0)
    freq = list(dict.fromkeys(m.group(0).strip() for m in WORD_FREQ.finditer(text)))
    max_dose = list(dict.fromkeys(m.group(0).strip(" ,") for m in MAX_DOSE.finditer(text)))
    low = " " + re.sub(r"\s+", " ", text.lower()) + " "
    meds = sorted({m.group(1) for m in _vocab_re(tuple(vocab)).finditer(low)}) if vocab else []
    meds = sorted({v for v in vocab if v in meds or (v in low and re.search(  # overlapping names, e.g. both forms
        r"(?<![a-z])" + re.escape(v) + r"(?![a-z])", low))}) if meds else []
    meds = [m for m in meds if not any(m != o and m in o for o in meds)]  # keep 'metformin hydrochloride' not both
    key = list(dict.fromkeys(m.group(0).lower() for m in SERIOUS_RE.finditer(text)))
    serious = section in ("boxed_warning", "contraindications", "do_not_use") or bool(DEADLY.search(text))
    return {"numbers": numbers, "quantities": quantities, "max_dose": max_dose, "frequency": freq,
            "medicines": meds, "serious": serious, "key_phrases": key}
