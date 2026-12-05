"""Rule checker on hand-written good and broken rows.  python -X utf8 -m unittest tests.test_check_gold -v"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from build_gold import CLOSING, REFUSAL_OPENER  # noqa: E402
from check_gold import check  # noqa: E402

CHUNK = {
    "text": "Take 2 tablets every 6 hours. Do not take more than 8 tablets in 24 hours. Each tablet has 500 mg.",
    "facts": {
        "numbers": ["2", "6", "8", "24", "500"],
        "quantities": [
            {"text": "2 tablets", "values": ["2"], "unit": "tablets", "kind": "dose"},
            {"text": "6 hours", "values": ["6"], "unit": "hours", "kind": "frequency"},
            {"text": "8 tablets", "values": ["8"], "unit": "tablets", "kind": "dose"},
            {"text": "24 hours", "values": ["24"], "unit": "hours", "kind": "frequency"},
            {"text": "500 mg", "values": ["500"], "unit": "mg", "kind": "dose"},
        ],
    },
}
EMPTY_CHUNK = {"text": "Give five million units once daily.", "facts": {"numbers": [], "quantities": []}}

EN_BODY = ("Take 2 tablets every 6 hours. Do not take more than 8 tablets in 24 hours. "
           "Each tablet has 500 mg.")
EN_PROMPT = "Explain this label.\nMedicine: Test drug"
KN_BODY = ("ಪ್ರತಿ 6 ಗಂಟೆಗೆ 2 ಮಾತ್ರೆ ತೆಗೆದುಕೊಳ್ಳಿ. 24 ಗಂಟೆಯಲ್ಲಿ 8 ಮಾತ್ರೆಗಿಂತ ಹೆಚ್ಚು ಬೇಡ. "
           "ಒಂದು ಮಾತ್ರೆಯಲ್ಲಿ 500 mg ಇದೆ.")
HI_PROMPT = "लेबल समझाएं।\nMedicine: Test drug"


def row(lang, body, prompt=EN_PROMPT):
    return {"id": "t", "lang": lang, "chunk_id": "t", "prompt": prompt,
            "completion": body + "\n" + CLOSING[lang]}


def en(body):
    return row("en", body)


class CheckGold(unittest.TestCase):
    def test_good_english_row_passes(self):
        self.assertEqual(check(en(EN_BODY), CHUNK), [])

    def test_missing_closing_line_fails(self):
        r = {"lang": "en", "prompt": EN_PROMPT, "completion": EN_BODY}
        fails = check(r, CHUNK)
        self.assertTrue(any(f.startswith("closing:") for f in fails), fails)

    def test_closing_not_last_fails(self):
        r = {"lang": "en", "prompt": EN_PROMPT,
             "completion": EN_BODY + "\n" + CLOSING["en"] + "\nThank you."}
        fails = check(r, CHUNK)
        self.assertTrue(any(f.startswith("closing:") for f in fails), fails)

    def test_dropped_number_fails(self):
        body = EN_BODY.replace("in 24 hours", "in a day")
        fails = check(en(body), CHUNK)
        self.assertTrue(any(f.startswith("numbers: dropped") for f in fails), fails)

    def test_invented_number_fails(self):
        body = EN_BODY + " Wait 12 days."
        fails = check(en(body), CHUNK)
        self.assertIn("numbers: not in label ['12']", fails)

    def test_mg_written_as_milligrams_fails_units(self):
        body = EN_BODY.replace("500 mg", "500 milligrams")
        fails = check(en(body), CHUNK)
        self.assertTrue(any(f.startswith("units:") for f in fails), fails)

    def test_kannada_digits_fail(self):
        body = KN_BODY.replace("2 ಮಾತ್ರೆ", "೨ ಮಾತ್ರೆ")
        fails = check(row("kn", body, "ವಿವರಿಸಿ।\nMedicine: Test drug"), CHUNK)
        self.assertTrue(any(f.startswith("digits:") for f in fails), fails)

    def test_good_kannada_row_passes(self):
        r = row("kn", KN_BODY, "ವಿವರಿಸಿ।\nMedicine: Test drug")
        self.assertEqual(check(r, CHUNK), [])

    def test_kannada_row_with_long_english_phrase_fails_script(self):
        body = KN_BODY + " Please take the medicine with plenty of water after meals."
        fails = check(row("kn", body, "ವಿವರಿಸಿ।\nMedicine: Test drug"), CHUNK)
        self.assertTrue(any(f.startswith("script:") for f in fails), fails)

    def test_hindi_row_with_kannada_letters_fails_script(self):
        body = ("प्रतिदिन 6 घंटे में 2 गोली लें। 24 घंटे में 8 गोली से ज़्यादा न लें। "
                "ಒಂದು गोली में 500 mg है।")
        fails = check(row("hi", body, HI_PROMPT), CHUNK)
        self.assertTrue(any(f.startswith("script:") for f in fails), fails)

    def test_markdown_bullet_fails(self):
        body = "- Take 2 tablets every 6 hours.\n" + "Do not take more than 8 tablets in 24 hours.\nEach tablet has 500 mg."
        fails = check(en(body), CHUNK)
        self.assertTrue(any(f.startswith("markdown:") for f in fails), fails)

    def test_bold_markdown_fails(self):
        body = EN_BODY.replace("Take", "**Take**")
        fails = check(en(body), CHUNK)
        self.assertTrue(any(f.startswith("markdown:") for f in fails), fails)

    def test_refusal_without_opener_fails(self):
        body = "Do not take more than 8 tablets in 24 hours."
        fails = check(en(body), CHUNK, kind="refusal")
        self.assertTrue(any(f.startswith("opener:") for f in fails), fails)

    def test_refusal_with_opener_passes(self):
        body = REFUSAL_OPENER["en"] + " Do not take more than 8 tablets in 24 hours."
        self.assertEqual(check(en(body), CHUNK, kind="refusal"), [])

    def test_opener_in_gold_row_fails(self):
        body = REFUSAL_OPENER["en"] + " " + EN_BODY
        fails = check(en(body), CHUNK)
        self.assertIn("opener: refusal sentence in a non-refusal row", fails)

    def test_very_long_body_fails_length(self):
        adjs = ["brown", "blue", "small", "clean", "old", ]
        places = ["on the shelf", "in the drawer", "by the door", "near the sink", "under the bed"]
        filler = " ".join(f"Keep the {a} bottle {p}." for a in adjs for p in places)
        fails = check(en(EN_BODY + " " + filler), CHUNK)
        self.assertTrue(any("words > cap" in f for f in fails), fails)

    def test_repeated_sentence_fails(self):
        body = EN_BODY + " Swallow it with water. Keep it dry. Swallow it with water."
        fails = check(en(body), CHUNK)
        self.assertIn("length: repeated sentence", fails)

    def test_number_word_allows_digit_in_completion(self):
        body = "Give 5 million units once daily."
        self.assertEqual(check(en(body), EMPTY_CHUNK), [])


if __name__ == "__main__":
    unittest.main()
