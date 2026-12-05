"""Fact extractor on hand-written snippets.  python -X utf8 -m unittest discover -s tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from facts import extract  # noqa: E402

VOCAB = ["acetaminophen", "warfarin", "metformin", "metformin hydrochloride", "aspirin", "ibuprofen"]


def q(f):
    return {(x["text"], x["unit"]) for x in f["quantities"]}


class Facts(unittest.TestCase):
    def test_simple_dose(self):
        f = extract("Take 500 mg twice daily.")
        self.assertIn(("500 mg", "mg"), q(f))
        self.assertIn("twice daily", f["frequency"])
        self.assertEqual(f["numbers"], ["500"])

    def test_range_hours(self):
        f = extract("Take 1 tablet every 4 to 6 hours while symptoms last.")
        self.assertIn(("4 to 6 hours", "hours"), q(f))
        self.assertIn("every 4 to 6 hours", f["frequency"])
        self.assertEqual(f["numbers"], ["1", "4", "6"])

    def test_hyphen_range(self):
        f = extract("Apply 2-3 drops in each eye.")
        self.assertEqual([x["values"] for x in f["quantities"]], [["2", "3"]])

    def test_decimal(self):
        f = extract("Each tablet contains 0.5 mg; children may take .25 mg.")
        self.assertEqual(f["numbers"], ["0.25", "0.5"])

    def test_thousands_separator(self):
        f = extract("Do not take more than 4,000 mg of acetaminophen in 24 hours.", "directions", VOCAB)
        self.assertIn("4000", f["numbers"])
        self.assertTrue(f["max_dose"][0].startswith("Do not take more than 4,000 mg"))
        self.assertEqual(f["medicines"], ["acetaminophen"])

    def test_mg_per_kg_and_per_day_max(self):
        f = extract("Children: 10 to 15 mg/kg every 6 hours, not to exceed 75 mg/kg/day.")
        units = {x["unit"] for x in f["quantities"]}
        self.assertTrue({"mg/kg", "mg/kg/day"} <= units)
        self.assertEqual(f["max_dose"], ["not to exceed 75 mg/kg/day"])

    def test_max_daily_dose_phrase(self):
        f = extract("The maximum recommended daily dose is 2,550 mg.")
        self.assertEqual(f["max_dose"], ["maximum recommended daily dose is 2,550 mg"])

    def test_concentration_and_percent(self):
        f = extract("Oral suspension 250 mg/5 mL. Cream 1% applied thinly.")
        self.assertTrue({("250 mg/5 mL", "mg/5 mL"), ("1%", "%")} <= q(f))

    def test_age_kind(self):
        f = extract("adults and children 12 years and over: take 2 caplets")
        ages = [x for x in f["quantities"] if x["kind"] == "age"]
        self.assertEqual(ages[0]["values"], ["12"])

    def test_number_word_with_digit(self):
        f = extract("take one (1) packet every 4 hours")
        self.assertIn(["1"], [x["values"] for x in f["quantities"] if x["unit"] == "packet"])

    def test_times_a_day(self):
        f = extract("Use 2 puffs 3 times a day.")
        self.assertIn(("3 times a day", "times a day"), q(f))
        self.assertIn(("2 puffs", "puffs"), q(f))

    def test_excludes_phone_numbers(self):
        f = extract("Call 1-800-222-1222 or (800) 555-0100, or 1-800-FDA-1088.")
        self.assertEqual(f["numbers"], [])

    def test_excludes_section_refs(self):
        f = extract("See Warnings (5.1) and Section 2.3 Dosage in Renal Impairment for 10 days.")
        self.assertEqual(f["numbers"], ["10"])

    def test_excludes_receptor_and_enzyme_names(self):
        f = extract("A beta 2 agonist and beta-2 blocker; CYP3A4 and CYP2D6; 5-HT3 and H2 blockers; COX-2.")
        self.assertEqual(f["numbers"], [])

    def test_excludes_disease_type_and_m2(self):
        f = extract("In type 2 diabetes, eGFR below 30 mL/min/1.73 m 2 is a contraindication.")
        self.assertNotIn("2", f["numbers"])
        self.assertIn("30", f["numbers"])

    def test_excludes_stats_study_ids_and_chemical_prefixes(self):
        f = extract("In Study 3 (n=40, p = 0.002) the 4-aminoquinoline gave 50 mg once daily.")
        self.assertEqual(f["numbers"], ["50"])

    def test_mg_per_m2_and_log10(self):
        f = extract("Give 4 to 60 mg/m 2 per day. Stop if no 2 log 10 drop at 12 weeks.")
        self.assertIn(("4 to 60 mg/m 2", "mg/m 2"), q(f))
        self.assertNotIn("10", f["numbers"])
        self.assertNotIn("drop", {x["unit"] for x in f["quantities"]})

    def test_time_not_age_without_age_words(self):
        f = extract("Cancers occurred between 1 and 63 months after treatment.")
        self.assertEqual(f["quantities"][0]["kind"], "time")

    def test_serious_flag_and_phrases(self):
        f = extract("WARNING: LACTIC ACIDOSIS. Cases of metformin-associated lactic acidosis resulted in death.",
                    "boxed_warning", VOCAB)
        self.assertTrue(f["serious"])
        self.assertIn("lactic acidosis", f["key_phrases"])
        self.assertIn("death", f["key_phrases"])
        self.assertEqual(f["medicines"], ["metformin"])

    def test_not_serious_plain_section(self):
        f = extract("Take with food to reduce stomach upset.", "dosage")
        self.assertFalse(f["serious"])

    def test_contraindication_is_serious(self):
        self.assertTrue(extract("Hypersensitivity to ibuprofen.", "contraindications", VOCAB)["serious"])

    def test_longest_medicine_name_kept(self):
        f = extract("Metformin hydrochloride tablets", "uses", VOCAB)
        self.assertEqual(f["medicines"], ["metformin hydrochloride"])


if __name__ == "__main__":
    unittest.main()
