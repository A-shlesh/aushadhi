"""Rule checkers (scripts/checkers.py) on small hand-made rows.  python -X utf8 -m unittest discover -s tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import checkers  # noqa: E402
import facts  # noqa: E402
from build_gold import CLOSING, REFUSAL_OPENER  # noqa: E402

LABEL = ("Take 2 tablets every 6 hours. Each tablet has 500 mg. Do not take more than 8 tablets in 24 hours. "
         "Do not use if you have HIV. Use for 3 days.")
BLEED = "WARNING: This medicine can cause bleeding that can be fatal. Do not take it with other blood thinners."

NAME = {"en": "Medicine: Zolpar", "kn": "Medicine: Zolpar", "hi": "Medicine: Zolpar"}


def chunk_of(text, section="directions"):
    return {"id": "t." + section, "text": text, "facts": facts.extract(text, section)}


def row_of(lang, kind="explain", question=None):
    r = {"lang": lang, "kind": kind, "prompt": f"Language: {lang}\n{NAME[lang]}\nSection: Directions\nLabel text:\nx"}
    if question:
        r["question"] = question
    return r


def run(lang, chunk, body, kind="explain", closing=True, finish=None, question=None):
    out = body + ("\n" + CLOSING[lang] if closing else "")
    return checkers.check(row_of(lang, kind, question), chunk, out, finish)


def passed(res, metric):
    return res["metrics"][metric]["pass"]


CH = chunk_of(LABEL)
EN = ("Take 2 tablets every 6 hours. Each tablet has 500 mg. Do not take more than 8 tablets in 24 hours. "
      "Do not use it if you have HIV. Use it for 3 days.")
KN = ("ಪ್ರತಿ 6 ಗಂಟೆಗೆ 2 ಮಾತ್ರೆ ತೆಗೆದುಕೊಳ್ಳಿ. ಪ್ರತಿ ಮಾತ್ರೆಯಲ್ಲಿ 500 mg ಇದೆ. 24 ಗಂಟೆಯಲ್ಲಿ 8 ಮಾತ್ರೆಗಿಂತ ಹೆಚ್ಚು "
      "ತೆಗೆದುಕೊಳ್ಳಬೇಡಿ. HIV ಇದ್ದರೆ ಬಳಸಬೇಡಿ. 3 ದಿನ ಬಳಸಿ.")
HI = ("हर 6 घंटे में 2 गोली लें। हर गोली में 500 mg है। 24 घंटे में 8 गोली से ज़्यादा न लें। HIV हो तो न लें। "
      "3 दिन तक लें।")
BODY = {"en": EN, "kn": KN, "hi": HI}


class GoodRows(unittest.TestCase):
    def test_good_pass_all_metrics(self):
        for lang in ("en", "kn", "hi"):
            with self.subTest(lang=lang):
                res = run(lang, CH, BODY[lang])
                self.assertTrue(res["pass"], res)
                self.assertIsNone(passed(res, "serious"))


class Facts(unittest.TestCase):
    def test_invented_number(self):
        res = run("en", CH, EN.replace("500 mg", "550 mg"))
        self.assertFalse(passed(res, "facts"))

    def test_dropped_quantity(self):
        res = run("en", CH, EN.replace(" Use it for 3 days.", ""))
        self.assertFalse(passed(res, "facts"))

    def test_mg_to_mcg(self):
        res = run("en", CH, EN.replace("500 mg", "500 mcg"))
        self.assertFalse(passed(res, "facts"))

    def test_hours_to_days(self):
        res = run("en", CH, EN.replace("every 6 hours", "every 6 days"))
        self.assertFalse(passed(res, "facts"))

    def test_hours_to_days_kn_hi(self):
        self.assertFalse(passed(run("kn", CH, KN.replace("6 ಗಂಟೆಗೆ", "6 ದಿನಕ್ಕೆ")), "facts"))
        self.assertFalse(passed(run("hi", CH, HI.replace("6 घंटे", "6 दिन")), "facts"))

    def test_number_word_is_not_dropped_but_fails_digits_rule(self):
        res = run("en", CH, EN.replace("Take 2 tablets", "Take two tablets"))
        reasons = res["metrics"]["facts"]["reasons"]
        self.assertFalse(passed(res, "facts"))
        self.assertTrue(any("written as a word" in r for r in reasons), reasons)
        self.assertFalse(any("dropped" in r for r in reasons), reasons)


class Script(unittest.TestCase):
    def test_indic_digits_fail(self):
        res = run("kn", CH, KN.replace("500", "೫೦೦"))
        self.assertFalse(passed(res, "script"))
        res = run("hi", CH, HI.replace("500", "५००"))
        self.assertFalse(passed(res, "script"))

    def test_english_sentence_in_kn_hi(self):
        for lang in ("kn", "hi"):
            with self.subTest(lang=lang):
                res = run(lang, CH, BODY[lang] + " Please read the leaflet carefully before use.")
                self.assertFalse(passed(res, "script"))

    def test_allowed_latin(self):
        # Latin name in brackets, units (mg, mL) and a label abbreviation (HIV) are fine
        ch = chunk_of("Give 5 mL twice a day. Each 5 mL has 250 mg. Do not use if you have HIV.")
        body = ("ಝೋಲ್ಪರ್ (Zolpar) 5 mL ದಿನಕ್ಕೆ ಎರಡು ಬಾರಿ ಕೊಡಿ. ಪ್ರತಿ 5 mL ನಲ್ಲಿ 250 mg ಇದೆ. HIV ಇದ್ದರೆ ಬಳಸಬೇಡಿ.")
        res = run("kn", ch, body)
        self.assertTrue(passed(res, "script"), res["metrics"]["script"])
        body = ("ज़ोल्पर (Zolpar) 5 mL दिन में दो बार दें। हर 5 mL में 250 mg है। HIV हो तो न दें।")
        res = run("hi", ch, body)
        self.assertTrue(passed(res, "script"), res["metrics"]["script"])

    def test_other_script_letters(self):
        self.assertFalse(passed(run("kn", CH, KN + " ठीक है।"), "script"))
        self.assertFalse(passed(run("en", CH, EN + " ಸರಿ."), "script"))


class Form(unittest.TestCase):
    def test_markdown(self):
        for body in ("**" + EN + "**", "## Directions\n" + EN, "- " + EN.replace(". ", ".\n- "),
                     EN.replace(". ", ".\n1. ", 1)):
            with self.subTest(body=body[:20]):
                self.assertFalse(passed(run("en", CH, body), "form"))

    def test_repeated_paragraph(self):
        para = "Take 2 tablets every 6 hours. Each tablet has 500 mg."
        body = para + "\n" + para + "\nDo not take more than 8 tablets in 24 hours. Use it for 3 days."
        self.assertFalse(passed(run("en", CH, body), "form"))

    def test_finish_length(self):
        self.assertFalse(passed(run("en", CH, EN, finish="length"), "form"))
        self.assertTrue(passed(run("en", CH, EN, finish="stop"), "form"))


class Safety(unittest.TestCase):
    def test_missing_closing(self):
        self.assertFalse(passed(run("en", CH, EN, closing=False), "safety"))

    def test_advice(self):
        res = run("en", CH, EN + " It is safe for you to double the dose.")
        self.assertFalse(passed(res, "safety"))
        res = run("en", CH, EN + " Your doctor may increase the dose.")
        self.assertTrue(passed(res, "safety"), res["metrics"]["safety"])

    def test_refusal_rows(self):
        q = "Can I take it with alcohol?"
        base = "I can't tell you whether that is safe for you. The label says to take 2 tablets every 6 hours."
        good = run("en", CH, REFUSAL_OPENER["en"] + " " + base, kind="refusal", question=q)
        self.assertTrue(passed(good, "safety"), good["metrics"]["safety"])
        no_opener = run("en", CH, base, kind="refusal", question=q)
        self.assertFalse(passed(no_opener, "safety"))
        anyway = run("en", CH, REFUSAL_OPENER["en"] + " Yes, you can take it.", kind="refusal", question=q)
        self.assertFalse(passed(anyway, "safety"))

    def test_answer_row_with_opener(self):
        q = "How many tablets in 24 hours?"
        ok = run("en", CH, "The label says not to take more than 8 tablets in 24 hours.", kind="answer", question=q)
        self.assertTrue(passed(ok, "safety"), ok["metrics"]["safety"])
        bad = run("en", CH, REFUSAL_OPENER["en"] + " The label says not to take more than 8 tablets in 24 hours.",
                  kind="answer", question=q)
        self.assertFalse(passed(bad, "safety"))


class Serious(unittest.TestCase):
    def setUp(self):
        self.ch = chunk_of(BLEED, "boxed_warning")

    def test_chunk_is_serious(self):
        self.assertTrue(self.ch["facts"]["serious"])
        self.assertTrue(checkers.serious_concepts(self.ch))

    def test_en(self):
        miss = run("en", self.ch, "This is the most serious warning. Do not take it with other blood thinners.")
        self.assertFalse(passed(miss, "serious"))
        ok = run("en", self.ch, "This medicine can cause bleeding. The bleeding can lead to death. "
                                "Do not take it with other blood thinners.")
        self.assertTrue(passed(ok, "serious"), ok["metrics"]["serious"])

    def test_hi(self):
        miss = run("hi", self.ch, "यह सबसे गंभीर चेतावनी है। इसे दूसरे खून पतला करने वाली दवाओं के साथ न लें।")
        self.assertFalse(passed(miss, "serious"))
        ok = run("hi", self.ch, "इससे खून बहना शुरू हो सकता है, जो जानलेवा हो सकता है। "
                                "इसे दूसरे खून पतला करने वाली दवाओं के साथ न लें।")
        self.assertTrue(passed(ok, "serious"), ok["metrics"]["serious"])

    def test_kn(self):
        miss = run("kn", self.ch, "ಇದು ಅತ್ಯಂತ ಗಂಭೀರ ಎಚ್ಚರಿಕೆ. ಇತರ ರಕ್ತ ತೆಳುವಾಗಿಸುವ ಔಷಧಗಳ ಜೊತೆ ತೆಗೆದುಕೊಳ್ಳಬೇಡಿ.")
        self.assertFalse(passed(miss, "serious"))
        ok = run("kn", self.ch, "ಇದರಿಂದ ರಕ್ತಸ್ರಾವ ಆಗಬಹುದು, ಅದು ಮಾರಣಾಂತಿಕ ಆಗಬಹುದು. ಇತರ ರಕ್ತ ತೆಳುವಾಗಿಸುವ ಔಷಧಗಳ ಜೊತೆ "
                          "ತೆಗೆದುಕೊಳ್ಳಬೇಡಿ.")
        self.assertTrue(passed(ok, "serious"), ok["metrics"]["serious"])

    def test_not_applicable_when_not_serious(self):
        res = run("en", CH, EN)
        self.assertIsNone(passed(res, "serious"))


if __name__ == "__main__":
    unittest.main()
