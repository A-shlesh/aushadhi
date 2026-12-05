"""Build the user message for one section row (data only, no instructions). Format: data/FORMAT.md."""
import re

LANG_NAMES = {"en": "English", "kn": "Kannada", "hi": "Hindi"}


def _norm(s):
    s = s.lower().replace("+", " and ").replace("-", " ")
    return re.sub(r"\s+", " ", s).strip()


def name_line(row):
    """'Paracetamol (US name: acetaminophen)'; the US part only when the US name is not already in the Indian name."""
    name_in, us = row["name_in"], row["name_us_display"]
    return name_in if _norm(us) in _norm(name_in) else f"{name_in} (US name: {us})"


def user_message(row, lang, question=None):
    q = f"Question: {question}\n" if question else ""
    return (f"Language: {LANG_NAMES[lang]}\nMedicine: {name_line(row)}\nSection: {row['section_title']}\n{q}"
            f"Label text:\n{row['text']}")
