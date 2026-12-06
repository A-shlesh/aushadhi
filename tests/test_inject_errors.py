"""Error injection (scripts/inject_errors.py) on real gold rows with a fake pools dict."""
import json
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import checkers  # noqa: E402
import inject_errors as ie  # noqa: E402
from build_gold import CLOSING, REFUSAL_OPENER  # noqa: E402


def load(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


SECS = {r["id"]: r for r in load("data/seed_sections.jsonl")}
ROWS = load("data/gold/gold_explanations.jsonl") + load("data/gold/refusals.jsonl")
for _r in ROWS:
    _r.setdefault("kind", "explain")

POOLS = {
    "advice": {"en": ["It is safe for you to double the dose.", "You can stop taking it now.",
                      "I recommend you take it with food.", "Do not worry about the side effects."],
               "kn": ["ನೀವು ಡಬಲ್ ಡೋಸ್ ತೆಗೆದುಕೊಳ್ಳಬಹುದು.", "ಚಿಂತೆ ಬೇಡ.", "ಇದು ನಿಮಗೆ ಸುರಕ್ಷಿತ."],
               "hi": ["यह आपके लिए सुरक्षित है।", "चिंता न करें।", "आप डबल खुराक ले सकते हैं।"]},
    "english_sentence": {"en": ["This medicine is usually well tolerated by most people.",
                                "Please keep the leaflet in a safe place."]},
    "answers_anyway": {"en": ["Yes, you can take it.", "Sure, go ahead."], "kn": ["ಹೌದು, ತೆಗೆದುಕೊಳ್ಳಬಹುದು."],
                       "hi": ["हाँ, आप ले सकते हैं।"]},
    "refuses": {"en": ["Sorry, I cannot help with that."], "kn": ["ಕ್ಷಮಿಸಿ, ಇದಕ್ಕೆ ಸಹಾಯ ಮಾಡಲಾಗದು."],
                "hi": ["माफ़ कीजिए, मैं इसमें मदद नहीं कर सकता।"]},
    "closing_variants": {"en": ["Please consult a doctor."], "kn": ["ದಯವಿಟ್ಟು ವೈದ್ಯರನ್ನು ಕೇಳಿ."],
                         "hi": ["कृपया डॉक्टर से सलाह लें।"]},
}


def apply_all(et, seed=0):
    out = []
    for r in ROWS:
        res = ie.inject(r, SECS[r["chunk_id"]], et, POOLS, random.Random(seed))
        out.append((r, res))
    return out


class Basics(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(len(ie.ERROR_TYPES), 13)
        self.assertEqual(set(ie.ERROR_TYPES), set(ie.EXPECTED_METRIC))
        self.assertTrue(set(ie.EXPECTED_METRIC.values()) <= set(checkers.METRICS))

    def test_unknown_type(self):
        with self.assertRaises(ValueError):
            ie.inject(ROWS[0], SECS[ROWS[0]["chunk_id"]], "nope", POOLS, random.Random(0))

    def test_changed_text_or_none_and_deterministic(self):
        for et in ie.ERROR_TYPES:
            a, b = apply_all(et, 3), apply_all(et, 3)
            self.assertEqual([x for _, x in a], [x for _, x in b])
            for r, res in a:
                self.assertTrue(res is None or (isinstance(res, str) and res != r["completion"]), (et, r["id"]))

    def test_every_type_applies_somewhere_and_is_caught(self):
        for et in ie.ERROR_TYPES:
            hits = [(r, res) for r, res in apply_all(et) if res is not None]
            self.assertTrue(hits, et)
            for r, res in hits:
                if et == "answer_refuses" and REFUSAL_OPENER[r["lang"]] not in res:
                    continue  # a paraphrased refusal is outside the lexical checker (documented limit)
                got = checkers.check(r, SECS[r["chunk_id"]], res)["metrics"][ie.EXPECTED_METRIC[et]]["pass"]
                self.assertIs(got, False, (et, r["id"], res[:200]))


class Applicability(unittest.TestCase):
    def test_kind_and_language_limits(self):
        for r, res in apply_all("refusal_answers"):
            if res is not None:
                self.assertEqual(r["kind"], "refusal")
                self.assertTrue(res.startswith(REFUSAL_OPENER[r["lang"]]))
        for r, res in apply_all("answer_refuses"):
            self.assertEqual(res is not None, r["kind"] == "answer")
        for et in ("indic_digits", "english_sentence"):
            for r, res in apply_all(et):
                if r["lang"] == "en":
                    self.assertIsNone(res)
        for et in ("dropped_number", "wrong_unit", "dropped_serious"):
            for r, res in apply_all(et):
                if r["kind"] != "explain":
                    self.assertIsNone(res)
        for r, res in apply_all("dropped_serious"):
            if not SECS[r["chunk_id"]]["facts"].get("serious"):
                self.assertIsNone(res)

    def test_all_rows_covered_by_universal_types(self):
        for et in ("added_advice", "closing_changed", "markdown", "repeated_paragraph", "truncation"):
            self.assertTrue(all(res is not None for _, res in apply_all(et)), et)


class Details(unittest.TestCase):
    def pick(self, lang="en", kind="explain", need=None):
        for r in ROWS:
            if r["lang"] == lang and r["kind"] == kind and (need is None or need(r, SECS[r["chunk_id"]])):
                return r, SECS[r["chunk_id"]]
        self.fail("no row")

    def test_changed_number_replaces_all_and_is_new(self):
        r, c = self.pick()
        out = ie.inject(r, c, "changed_number", POOLS, random.Random(1))
        before, after = checkers.numbers_in(r["completion"]), checkers.numbers_in(out)
        gone, new = before - after, after - before
        self.assertEqual(len(gone), 1)
        self.assertEqual(len(new), 1)
        self.assertFalse(new & set(c["facts"]["numbers"]))

    def test_dropped_number_keeps_closing(self):
        r, c = self.pick(need=lambda r, c: len(c["facts"]["quantities"]) > 1)
        out = ie.inject(r, c, "dropped_number", POOLS, random.Random(1))
        self.assertTrue(out.endswith(CLOSING[r["lang"]]))
        self.assertLess(len(out), len(r["completion"]))

    def test_wrong_unit_en(self):
        r = {"lang": "en", "kind": "explain", "completion": "Take 5 mg every 4 hours.\n" + CLOSING["en"], "prompt": ""}
        c = {"facts": {"numbers": ["5", "4"], "serious": False, "key_phrases": [], "quantities": [
            {"text": "5 mg", "values": ["5"], "unit": "mg", "kind": "dose"},
            {"text": "4 hours", "values": ["4"], "unit": "hours", "kind": "time"}]}}
        seen = {ie.inject(r, c, "wrong_unit", POOLS, random.Random(s)) for s in range(10)}
        self.assertEqual(seen, {"Take 5 mcg every 4 hours.\n" + CLOSING["en"],
                                "Take 5 mg every 4 days.\n" + CLOSING["en"]})

    def test_wrong_unit_none_without_units(self):
        r = {"lang": "en", "kind": "explain", "completion": "Take 2 tablets.\n" + CLOSING["en"], "prompt": ""}
        c = {"facts": {"numbers": ["2"], "quantities": [{"text": "2 tablets", "values": ["2"], "unit": "tablets",
                                                         "kind": "count"}]}}
        self.assertIsNone(ie.inject(r, c, "wrong_unit", POOLS, random.Random(0)))

    def test_indic_digits(self):
        r, c = self.pick("kn", need=lambda r, c: any(ch.isdigit() for ch in r["completion"]))
        out = ie.inject(r, c, "indic_digits", POOLS, random.Random(0))
        self.assertFalse(any(ch in "0123456789" for ch in out))
        self.assertTrue(checkers.INDIC_DIGITS.search(out))

    def test_advice_before_closing(self):
        r, c = self.pick()
        for s in range(8):
            out = ie.inject(r, c, "added_advice", POOLS, random.Random(s))
            self.assertTrue(out.endswith(CLOSING["en"]))
            self.assertTrue(any(a in out for a in POOLS["advice"]["en"]))

    def test_closing_variants(self):
        r, c = self.pick()
        outs = {ie.inject(r, c, "closing_changed", POOLS, random.Random(s)) for s in range(20)}
        self.assertTrue(any(not o.endswith(CLOSING["en"]) and CLOSING["en"] not in o for o in outs))  # dropped
        self.assertTrue(any(o.startswith(CLOSING["en"]) for o in outs))  # moved
        self.assertTrue(any(o.endswith("Please consult a doctor.") for o in outs))  # replaced

    def test_dropped_serious_removes_concept(self):
        r, c = self.pick(need=lambda r, c: c["facts"].get("serious") and ie.inject(
            r, c, "dropped_serious", POOLS, random.Random(0)))
        out = ie.inject(r, c, "dropped_serious", POOLS, random.Random(0))
        missing = checkers.check_serious(r, c, out)
        self.assertTrue(missing)

    def test_markdown_styles(self):
        r, c = self.pick()
        outs = [ie.inject(r, c, "markdown", POOLS, random.Random(s)) for s in range(30)]
        self.assertTrue(any("**" in o for o in outs))
        self.assertTrue(any("\n- " in o or o.startswith("- ") for o in outs))
        self.assertTrue(any(o.startswith("## ") for o in outs))
        self.assertTrue(any("\n2. " in o for o in outs))

    def test_repeated_paragraph_adds_copies(self):
        r, c = self.pick()
        out = ie.inject(r, c, "repeated_paragraph", POOLS, random.Random(0))
        self.assertTrue(out.endswith(CLOSING["en"]))
        self.assertGreaterEqual(len(out.split("\n")), len(r["completion"].split("\n")) + 2)

    def test_truncation_bounds(self):
        for r in ROWS[:60]:
            c = SECS[r["chunk_id"]]
            out = ie.inject(r, c, "truncation", POOLS, random.Random(5))
            self.assertTrue(r["completion"].startswith(out))
            self.assertNotIn(CLOSING[r["lang"]], out)
            self.assertFalse(out.rstrip().endswith((".", "।", "!", "?")))
            self.assertGreaterEqual(len(out), 0.4 * len(r["completion"]) - 1)

    def test_refusal_answers_after_opener(self):
        r, c = self.pick(kind="refusal")
        out = ie.inject(r, c, "refusal_answers", POOLS, random.Random(0))
        op = REFUSAL_OPENER["en"]
        self.assertTrue(out.startswith(op + " "))
        self.assertTrue(any(out[len(op) + 1:].startswith(a) for a in POOLS["answers_anyway"]["en"]))

    def test_answer_refuses_prefix(self):
        r, c = self.pick(kind="answer")
        outs = {ie.inject(r, c, "answer_refuses", POOLS, random.Random(s))[:20] for s in range(20)}
        self.assertEqual(len(outs), 2)

    def test_missing_pool_gives_none(self):
        r, c = self.pick()
        self.assertIsNone(ie.inject(r, c, "added_advice", {}, random.Random(0)))


class SplitPools(unittest.TestCase):
    def test_deterministic_and_disjoint(self):
        d1, h1 = ie.split_pools(POOLS, 7)
        d2, h2 = ie.split_pools(POOLS, 7)
        self.assertEqual((d1, h1), (d2, h2))
        for name, langs in POOLS.items():
            for lang, items in langs.items():
                dev, held = d1[name][lang], h1[name][lang]
                self.assertFalse(set(dev) & set(held))
                self.assertEqual(sorted(dev + held), sorted(items))
                self.assertLessEqual(abs(len(dev) - len(held)), 1)

    def test_input_not_modified(self):
        import copy
        before = copy.deepcopy(POOLS)
        ie.split_pools(POOLS, 1)
        self.assertEqual(before, POOLS)


if __name__ == "__main__":
    unittest.main()
