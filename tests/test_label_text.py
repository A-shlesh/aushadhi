"""Cleaning, dedupe, bullets, chunking and label picking.  python -X utf8 -m unittest discover -s tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from label_text import chunk, clean, generic_named, pick_label, split_otc_warnings  # noqa: E402


class Cleaning(unittest.TestCase):
    # --- the Phase 0 spot-checks, now saved as tests ---
    def test_strips_numbered_heading(self):
        self.assertEqual(clean("2 DOSAGE AND ADMINISTRATION Take one tablet daily.", "dosage_and_administration"),
                         "Take one tablet daily.")

    def test_strips_directions_heading(self):
        self.assertEqual(clean("Directions adults: take 2 tablets", "dosage_and_administration"),
                         "adults: take 2 tablets")

    def test_keeps_otc_meaningful_heading(self):
        self.assertTrue(clean("Do not use if you are allergic to aspirin", "do_not_use").startswith("Do not use"))

    def test_removes_see_reference_brackets(self):
        self.assertEqual(clean("Lactic acidosis may occur [see Warnings and Precautions (5.1)].", "warnings"),
                         "Lactic acidosis may occur.")

    def test_removes_see_reference_parentheses(self):
        self.assertEqual(clean("Use with caution (see PRECAUTIONS (5.2)) in elderly.", "warnings"),
                         "Use with caution in elderly.")

    def test_removes_cut_reference_tail(self):
        self.assertEqual(clean("Do not use in renal failure, Contraindications ]. Next.", "x"),
                         "Do not use in renal failure. Next.")

    def test_removes_paren_section_numbers(self):
        self.assertEqual(clean("Hypoglycemia can occur (5.3). Monitor glucose.", "warnings"),
                         "Hypoglycemia can occur. Monitor glucose.")

    def test_removes_inline_section_numbers(self):
        self.assertEqual(clean("Risks are listed. 5.2 Hypoglycemia Low sugar may occur.", "warnings"),
                         "Risks are listed. Hypoglycemia Low sugar may occur.")

    def test_removes_us_reporting_boilerplate(self):
        t = ("Nausea was common. To report SUSPECTED ADVERSE REACTIONS, contact Acme at 1-800-555-0100 or FDA at "
             "1-800-FDA-1088 or www.fda.gov/medwatch. Rash was rare.")
        self.assertEqual(clean(t, "adverse_reactions"), "Nausea was common. Rash was rare.")

    def test_soft_hyphen_and_quotes(self):
        self.assertEqual(clean("metformin\xad associated risk; don’t stop", "x"),
                         "metformin-associated risk; don't stop")

    def test_wording_unchanged(self):
        t = "Take with food. Swallow whole; do not crush or chew."
        self.assertEqual(clean(t, "x"), t)

    # --- issue 1: Highlights repeats ---
    def test_dedupe_highlights_repeat(self):
        raw = ("4 CONTRAINDICATIONS Metformin is contraindicated in patients with: Severe renal impairment "
               "(eGFR below 30 mL/min/1.73 m 2 ) [see Warnings and Precautions (5.1) ]. Hypersensitivity to "
               "metformin. Acute or chronic metabolic acidosis, including diabetic ketoacidosis, with or without "
               "coma. Severe renal impairment (eGFR below 30 mL/min/1.73 m 2 ) ( 4 , 5.1 ) Hypersensitivity to "
               "metformin ( 4 ) Acute or chronic metabolic acidosis, including diabetic ketoacidosis, with or "
               "without coma. ( 4 )")
        out = clean(raw, "contraindications")
        self.assertEqual(out.count("Hypersensitivity to metformin"), 1)
        self.assertEqual(out.count("Severe renal impairment"), 1)
        self.assertEqual(out.count("metabolic acidosis"), 1)

    def test_dedupe_keeps_fuller_later_sentence(self):
        out = clean("Severe dizziness may occur ( 5.2 ) Severe dizziness may occur in adults over 65.", "x")
        self.assertEqual(out, "Severe dizziness may occur in adults over 65.")

    def test_dedupe_against_other_sections(self):
        out = clean("Keep out of reach of children. Liver warning: severe damage may occur.", "",
                    seen=["keep out of reach of children"])
        self.assertEqual(out, "Liver warning: severe damage may occur.")

    # --- issue 2: bullets ---
    def test_bullets_on_own_lines(self):
        out = clean("Stop use and ask a doctor if • pain gets worse • fever lasts more than 3 days", "stop_use")
        self.assertEqual(out, "Stop use and ask a doctor if\n• pain gets worse\n• fever lasts more than 3 days")

    def test_square_bullets_normalized(self):
        out = clean("When using this product ■ do not exceed dose ■ drowsiness may occur", "when_using")
        self.assertEqual(out.splitlines(), ["When using this product", "• do not exceed dose",
                                            "• drowsiness may occur"])

    def test_wingdings_bullet_glyphs(self):
        out = clean("Stop use and ask a doctor if  pain gets worse fever lasts", "stop_use")
        self.assertEqual(out.splitlines(), ["Stop use and ask a doctor if", "• pain gets worse", "• fever lasts"])

    def test_invisible_marks_removed(self):
        self.assertEqual(clean("Do not use ‎concomitantly.", "x"), "Do not use concomitantly.")

    def test_boxed_warning_highlights_pointer(self):
        out = clean("WARNING: BLEEDING RISK • Can cause fatal bleeding. BLEEDING RISK See full prescribing "
                    "information for complete boxed warning. Can cause fatal bleeding. ( 5.1 )", "boxed_warning")
        self.assertEqual(out, "WARNING: BLEEDING RISK\n• Can cause fatal bleeding.")

    def test_sentence_after_list_on_new_line(self):
        out = clean("Stop use if • redness is present These could be signs of a serious condition.", "stop_use")
        self.assertEqual(out.splitlines()[-1], "These could be signs of a serious condition.")

    def test_hyphen_ranges_not_bullets(self):
        self.assertEqual(clean("Take for 2 - 3 days.", "x"), "Take for 2 - 3 days.")

    def test_hyphen_bullets_when_list(self):
        out = clean("Do not use - if you are allergic - with other pain relievers", "do_not_use")
        self.assertEqual(out.count("\n• "), 2)


class OtcWarnings(unittest.TestCase):
    def test_split_at_drug_facts_headings(self):
        t = ("Liver warning: may cause damage. Do not use with other drugs. Ask a doctor before use if you have "
             "liver disease Stop use and ask a doctor if pain lasts")
        fields = [f for f, _ in split_otc_warnings(t)]
        self.assertEqual(fields, [None, "do_not_use", "ask_doctor", "stop_use"])


class Chunking(unittest.TestCase):
    def test_short_text_one_chunk(self):
        self.assertEqual(chunk("One. Two.", 1200), ["One. Two."])

    def test_chunks_within_limit_on_sentence_bounds(self):
        text = " ".join(f"Sentence number {i} is here." for i in range(200))
        parts = chunk(text, 1200)
        self.assertTrue(all(len(p) <= 1200 for p in parts))
        self.assertTrue(all(p.endswith(".") for p in parts))
        self.assertEqual(" ".join(parts), text)

    def test_chunks_are_balanced(self):
        text = " ".join(f"Sentence number {i} is here." for i in range(50))  # ~1,400 chars
        parts = chunk(text, 1200)
        self.assertEqual(len(parts), 2)
        self.assertGreater(min(len(p) for p in parts), 400)

    def test_bullets_never_split_mid_item(self):
        text = "Directions\n" + "\n".join(f"• item {i} take one tablet every day" for i in range(60))
        for p in chunk(text, 1200):
            for line in p.splitlines():
                self.assertTrue(line.startswith("•") or line == "Directions")


def lab(generic, brand, route="ORAL", subs=1, t="20240101", **secs):
    d = {"openfda": {"generic_name": [generic], "brand_name": [brand], "route": [route],
                     "substance_name": [generic.upper()] * subs, "product_type": ["HUMAN PRESCRIPTION DRUG"]},
         "effective_time": t, "set_id": brand}
    d.update({k: [v] for k, v in secs.items()})
    return d


class Picking(unittest.TestCase):
    # --- issue 3: prefer generic-named labels ---
    def test_generic_named_beats_brand(self):
        a = lab("albuterol sulfate", "PROAIR RESPICLICK", "RESPIRATORY (INHALATION)", t="20250101",
                indications_and_usage="x", boxed_warning="y")
        b = lab("albuterol sulfate", "Albuterol Sulfate", "RESPIRATORY (INHALATION)", t="20200101",
                indications_and_usage="x")
        self.assertEqual(pick_label([a, b], routes=("RESPIRATORY (INHALATION)",))["set_id"], "Albuterol Sulfate")

    def test_generic_named_levels(self):
        self.assertEqual(generic_named(lab("metformin hydrochloride", "Metformin Hydrochloride")), 2)
        self.assertEqual(generic_named(lab("metformin hydrochloride", "Metformin ER")), 1)
        self.assertEqual(generic_named(lab("acetaminophen", "Vitapirena")), 0)

    def test_single_ingredient_first(self):
        a = lab("x", "x", subs=2, t="20250101")
        b = lab("x", "x", subs=1, t="20200101")
        self.assertIs(pick_label([a, b]), b)

    def test_route_then_sections_then_newest(self):
        a = lab("x", "x", route="TOPICAL", indications_and_usage="u")
        b = lab("x", "x", route="ORAL", t="20200101")
        c = lab("x", "x", route="ORAL", t="20210101")
        self.assertIs(pick_label([a, b, c], routes=("ORAL",)), c)


if __name__ == "__main__":
    unittest.main()
