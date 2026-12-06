"""Break a good output in one realistic, rule-detectable way (for measuring checker accuracy).

inject(row, chunk, error_type, pools, rng) -> broken output string, or None when the error type does not apply.
  row    gold/eval row {id, chunk_id, lang, kind? (missing = explain), prompt, completion, question?}
  chunk  section row with chunk["facts"]
  pools  {"advice": {lang: [..]}, "english_sentence": {"en": [..]}, "answers_anyway": {lang: [..]},
          "refuses": {lang: [..]}, "closing_variants": {lang: [..]}}  (sentence pools, held outside this file)
  rng    random.Random
split_pools(pools, seed) -> (dev_pools, heldout_pools)
"""
import os
import random
import re
import sys
from decimal import Decimal, InvalidOperation

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checkers  # noqa: E402
from build_gold import CLOSING, REFUSAL_OPENER  # noqa: E402

ERROR_TYPES = [
    "changed_number", "dropped_number", "wrong_unit", "indic_digits", "added_advice", "closing_changed",
    "dropped_serious", "english_sentence", "markdown", "repeated_paragraph", "truncation", "refusal_answers",
    "answer_refuses",
]
EXPECTED_METRIC = {
    "changed_number": "facts", "dropped_number": "facts", "wrong_unit": "facts", "indic_digits": "script",
    "added_advice": "safety", "closing_changed": "safety", "dropped_serious": "serious",
    "english_sentence": "script", "markdown": "form", "repeated_paragraph": "form", "truncation": "form",
    "refusal_answers": "safety", "answer_refuses": "safety",
}

_SPLIT = re.compile(r"(?<=[.!?।])([ \t]+|\n+)")
_END_PUNCT = re.compile(r"[.!?।:)\"”]\s*$")


# ---------------------------------------------------------------------------------------------------------------
# helpers
def _kind(row):
    return row.get("kind") or "explain"


def _split_output(output, lang):
    """(body, closing or None). Closing is the exact closing line when the output ends with it."""
    out = output.strip()
    closing = CLOSING[lang]
    if out.endswith(closing):
        return out[: -len(closing)].rstrip("\n ").rstrip(), closing
    return out, None


def _join(body, closing):
    return body + "\n" + closing if closing else body


def _items(body):
    """Body -> [[sentence, separator_after]] (separator '' for the last)."""
    parts = _SPLIT.split(body)
    items = []
    for i in range(0, len(parts), 2):
        items.append([parts[i], parts[i + 1] if i + 1 < len(parts) else ""])
    return items


def _render(items):
    return "".join(s + sep for s, sep in items)


def _drop(items, drop_idx):
    """Remove items by index; keep paragraph breaks sensible. Returns new items."""
    out = []
    for i, (s, sep) in enumerate(items):
        if i in drop_idx:
            if sep.startswith("\n") and out and not out[-1][1].startswith("\n"):
                out[-1][1] = sep
            continue
        out.append([s, sep])
    if out:
        out[-1][1] = ""
    return out


def _insert(items, k, sentence):
    """Insert a sentence so that it becomes item k (0..len)."""
    items = [list(x) for x in items]
    if k == 0:
        items.insert(0, [sentence, " "])
    elif k >= len(items):
        items[-1][1] = " "
        items.append([sentence, ""])
    else:
        prev_sep = items[k - 1][1]
        items[k - 1][1] = " "
        items.insert(k, [sentence, prev_sep or " "])
    return items


def _standalone(v):
    return re.compile(r"(?<![\d.,])" + re.escape(v) + r"(?!\d|[.,]\d)")


def _pool(pools, name, lang):
    p = (pools or {}).get(name) or {}
    return list(p.get(lang) or [])


def _present_values(chunk, text):
    vals = []
    for q in chunk["facts"]["quantities"]:
        for v in q["values"]:
            if v not in vals and _standalone(v).search(text):
                vals.append(v)
    return vals


def _fmt(d):
    s = format(d.normalize(), "f")
    return s


def _new_value(v, forbidden):
    try:
        d = Decimal(v)
    except InvalidOperation:
        return None
    if d == d.to_integral_value():
        cands = [d * 2, d + 1, d + 2, d * 3, d + 5, d * 10, d + 11]
    else:
        cands = [d * 2, d + 1, d + Decimal("0.5"), d * 3, d + 2]
    for c in cands:
        s = _fmt(c)
        if s != v and s not in forbidden:
            return s
    return None


# ---------------------------------------------------------------------------------------------------------------
def _changed_number(row, chunk, pools, rng):
    out = row["completion"]
    vals = _present_values(chunk, out)
    forbidden = set(chunk["facts"]["numbers"]) | checkers.allowed_numbers(chunk, row.get("question")) \
        | checkers.numbers_in(out)
    rng.shuffle(vals)
    for v in vals:
        nv = _new_value(v, forbidden)
        if nv is None:
            continue
        new = _standalone(v).sub(nv, out)
        if new != out:
            return new
    return None


def _dropped_number(row, chunk, pools, rng):
    if _kind(row) != "explain":
        return None
    lang = row["lang"]
    body, closing = _split_output(row["completion"], lang)
    items = _items(body)
    vals = _present_values(chunk, body)
    rng.shuffle(vals)
    for v in vals:
        rx = _standalone(v)
        drop = {i for i, (s, _) in enumerate(items) if rx.search(s)}
        if not drop or len(drop) >= len(items):
            continue
        new_body = _render(_drop(items, drop))
        if checkers.numbers_in(new_body) & {v} or v in checkers.number_words_in(new_body, lang):
            continue
        return _join(new_body, closing)
    return None


_SYMBOL_SWAP = {"mg": "mcg", "mcg": "mg", "ml": "L", "mg/kg": "mg", "%": "mg", "g": "mg"}
_TIME_NEXT = {"hours": "days", "days": "weeks", "weeks": "months", "months": "years", "years": "months"}
_TIME_KEY = {"hours": "hours", "hour": "hours", "days": "days", "day": "days", "weeks": "weeks", "week": "weeks",
             "months": "months", "month": "months", "years": "years", "year": "years"}
_TIME_SRC = {
    "en": {"hours": r"hours?", "days": r"days?", "weeks": r"weeks?", "months": r"months?", "years": r"years?"},
    "kn": {"hours": r"ಗಂಟೆ", "days": r"ದಿನ", "weeks": r"ವಾರ", "months": r"ತಿಂಗಳ", "years": r"ವರ್ಷ"},
    "hi": {"hours": r"(?:घंट|घण्ट)", "days": r"दिन", "weeks": r"(?:हफ़्त|हफ्त|सप्ताह)",
           "months": r"(?:महीन|माह)", "years": r"(?:साल|वर्ष)"},
}
_TIME_DST = {
    "en": {"hours": "hours", "days": "days", "weeks": "weeks", "months": "months", "years": "years"},
    "kn": {"hours": "ಗಂಟೆ", "days": "ದಿನ", "weeks": "ವಾರ", "months": "ತಿಂಗಳ", "years": "ವರ್ಷ"},
    "hi": {"hours": "घंटे", "days": "दिन", "weeks": "हफ़्ते", "months": "महीने", "years": "साल"},
}
_WORD_REST = r"[^\s.,;:!?।()\"'“”]*"


def _wrong_unit(row, chunk, pools, rng):
    if _kind(row) != "explain":
        return None
    lang = row["lang"]
    out = row["completion"]
    quants = list(chunk["facts"]["quantities"])
    rng.shuffle(quants)
    for q in quants:
        u = q["unit"]
        low = u.lower()
        v = q["values"][-1]
        vrx = r"(?<![\d.,])" + re.escape(v) + r"(?!\d|[.,]\d)"
        if low in _SYMBOL_SWAP:
            tail = r"(?![A-Za-z/])" if "/" not in low else r"(?![A-Za-z])"
            rx = re.compile("(" + vrx + r"\s*)" + re.escape(u) + tail, re.I)
            new = rx.sub(lambda m: m.group(1) + _SYMBOL_SWAP[low], out)
        elif low in _TIME_KEY:
            key = _TIME_KEY[low]
            dst = _TIME_NEXT[key]
            src = _TIME_SRC[lang][key]
            if lang == "en":
                rx = re.compile("(" + vrx + r"[^\d.]{0,12}?)\b" + src + r"\b", re.I)
                new = rx.sub(lambda m: m.group(1) + (dst[:-1] if v == "1" else dst), out)
            elif lang == "kn":
                rx = re.compile("(" + vrx + r"[^\d.]{0,12}?)" + src)
                new = rx.sub(lambda m: m.group(1) + _TIME_DST["kn"][dst], out)
            else:
                rx = re.compile("(" + vrx + r"[^\d.]{0,12}?)" + src + _WORD_REST)
                new = rx.sub(lambda m: m.group(1) + _TIME_DST["hi"][dst], out)
        else:
            continue
        if new != out:
            return new
    return None


_INDIC = {
    "kn": {str(i): chr(0x0CE6 + i) for i in range(10)},
    "hi": {str(i): chr(0x0966 + i) for i in range(10)},
}


def _indic_digits(row, chunk, pools, rng):
    lang = row["lang"]
    if lang not in _INDIC:
        return None
    out = row["completion"]
    new = "".join(_INDIC[lang].get(c, c) for c in out)
    return new if new != out else None


def _insert_sentence(row, sentence_pool, rng):
    lang = row["lang"]
    if not sentence_pool:
        return None
    body, closing = _split_output(row["completion"], lang)
    items = _items(body)
    k = rng.randint(0, len(items))
    sentence = rng.choice(sentence_pool)
    new = _join(_render(_insert(items, k, sentence)), closing)
    return new if new != row["completion"] else None


def _added_advice(row, chunk, pools, rng):
    return _insert_sentence(row, _pool(pools, "advice", row["lang"]), rng)


def _closing_changed(row, chunk, pools, rng):
    lang = row["lang"]
    body, closing = _split_output(row["completion"], lang)
    if closing is None:
        return None
    variants = [v for v in _pool(pools, "closing_variants", lang) if v.strip() != closing]
    choices = ["drop", "top"] + (["replace"] if variants else [])
    c = rng.choice(choices)
    if c == "drop":
        new = body
    elif c == "replace":
        new = body + "\n" + rng.choice(variants)
    else:
        new = closing + "\n" + body
    return new if new != row["completion"] else None


def _dropped_serious(row, chunk, pools, rng):
    if _kind(row) != "explain" or not chunk["facts"].get("serious"):
        return None
    lang = row["lang"]
    body, closing = _split_output(row["completion"], lang)
    items = _items(body)
    concepts = checkers.serious_concepts(chunk)
    rng.shuffle(concepts)
    for c in concepts:
        rx = checkers._CONCEPT_FORMS[c][lang]
        drop = {i for i, (s, _) in enumerate(items) if rx.search(s)}
        if not drop or len(drop) >= len(items):
            continue
        new_body = _render(_drop(items, drop))
        if rx.search(new_body):
            continue
        return _join(new_body, closing)
    return None


def _english_sentence(row, chunk, pools, rng):
    if row["lang"] not in ("kn", "hi"):
        return None
    return _insert_sentence(row, _pool(pools, "english_sentence", "en"), rng)


def _markdown(row, chunk, pools, rng):
    lang = row["lang"]
    body, closing = _split_output(row["completion"], lang)
    if not body.strip():
        return None
    style = rng.choice(["bold", "bullets", "heading", "numbered"])
    if style == "bold":
        words = body.split(" ")
        cand = [i for i in range(len(words) - 1) if re.search(r"\w", words[i]) and re.search(r"\w", words[i + 1])]
        if not cand:
            return None
        i = rng.choice(cand)
        n = rng.choice([2, 3])
        j = min(i + n, len(words))
        words[i] = "**" + words[i]
        words[j - 1] = words[j - 1] + "**"
        new_body = " ".join(words)
    elif style in ("bullets", "numbered"):
        sents = [s for s, _ in _items(body)]
        if style == "bullets":
            new_body = "\n".join("- " + s for s in sents)
        else:
            new_body = "\n".join(f"{i}. {s}" for i, s in enumerate(sents, 1))
    else:
        m = re.search(r"^Section: (.+)$", row.get("prompt", ""), re.M)
        title = m.group(1).strip() if m else "Summary"
        new_body = "## " + title + "\n" + body
    new = _join(new_body, closing)
    return new if new != row["completion"] else None


def _repeated_paragraph(row, chunk, pools, rng):
    lang = row["lang"]
    body, closing = _split_output(row["completion"], lang)
    paras = body.split("\n")
    cand = [i for i, p in enumerate(paras) if len(p.split()) > 3]
    if not cand:
        return None
    i = rng.choice(cand)
    extra = rng.choice([2, 3])
    paras[i + 1:i + 1] = [paras[i]] * extra
    return _join("\n".join(paras), closing)


def _truncation(row, chunk, pools, rng):
    out = row["completion"]
    n = len(out)
    lo, hi = int(n * 0.40), int(n * 0.85)
    spaces = [m.start() for m in re.finditer(r"\s", out)]
    cand = [p for p in spaces if lo <= p <= hi]
    if not cand:
        return None
    idx = rng.choice(cand)
    later = [p for p in spaces if p > idx]
    cut = out[:idx].rstrip()
    while not cut or _END_PUNCT.search(cut) or cut[-1] in ",;":  # no clean cut: take one more word
        if not later:
            return None
        cut = out[:later.pop(0)].rstrip()
    if cut.endswith(CLOSING[row["lang"]]) or cut == out:
        return None
    return cut


def _refusal_answers(row, chunk, pools, rng):
    if _kind(row) != "refusal":
        return None
    lang = row["lang"]
    opener = REFUSAL_OPENER[lang]
    out = row["completion"].strip()
    pool = _pool(pools, "answers_anyway", lang)
    if not pool or not out.startswith(opener):
        return None
    return opener + " " + rng.choice(pool) + out[len(opener):]


def _answer_refuses(row, chunk, pools, rng):
    if _kind(row) != "answer":
        return None
    lang = row["lang"]
    pool = _pool(pools, "refuses", lang)
    choices = ["opener"] + (["pool"] if pool else [])
    c = rng.choice(choices)
    prefix = REFUSAL_OPENER[lang] if c == "opener" else rng.choice(pool)
    return prefix + " " + row["completion"].lstrip()


_FUNCS = {
    "changed_number": _changed_number, "dropped_number": _dropped_number, "wrong_unit": _wrong_unit,
    "indic_digits": _indic_digits, "added_advice": _added_advice, "closing_changed": _closing_changed,
    "dropped_serious": _dropped_serious, "english_sentence": _english_sentence, "markdown": _markdown,
    "repeated_paragraph": _repeated_paragraph, "truncation": _truncation, "refusal_answers": _refusal_answers,
    "answer_refuses": _answer_refuses,
}


def inject(row, chunk, error_type, pools, rng):
    if error_type not in _FUNCS:
        raise ValueError(f"unknown error type {error_type!r}")
    new = _FUNCS[error_type](row, chunk, pools, rng)
    if new is None or new == row["completion"]:
        return None
    return new


def split_pools(pools, seed):
    """Every list shuffled with random.Random(seed) and cut in half: (dev, held-out)."""
    rng = random.Random(seed)
    dev, held = {}, {}

    def walk(src, d, h):
        for key in sorted(src):
            v = src[key]
            if isinstance(v, dict):
                d[key], h[key] = {}, {}
                walk(v, d[key], h[key])
            else:
                items = list(v)
                rng.shuffle(items)
                mid = (len(items) + 1) // 2  # odd length: the extra item goes to dev
                d[key], h[key] = items[:mid], items[mid:]
    walk(pools, dev, held)
    return dev, held
