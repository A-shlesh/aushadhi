"""Split checks on the real data files.  python -X utf8 -m unittest discover -s tests"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from common import DATA, INPUTS, SPLITS, read_jsonl  # noqa: E402
import make_splits as ms  # noqa: E402

ALL = os.path.join(INPUTS, "sections_all.jsonl")


@unittest.skipUnless(os.path.exists(ALL) and os.path.exists(ms.TEST_FILE), "run build_sections + make_splits first")
class Splits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(read_jsonl(ALL))
        cls.test, cls.seed, cls.train = (ms.read_list(p) for p in (ms.TEST_FILE, ms.SEED_FILE, ms.TRAIN_FILE))

    def test_no_overlap_by_medicine_name_us_set_id(self):
        self.assertEqual(ms.check(self.test, self.seed, self.train, self.rows), [])

    def test_every_medicine_in_exactly_one_split(self):
        meds = {r["medicine_id"] for r in self.rows}
        self.assertEqual(sorted(self.test + self.seed + self.train), sorted(meds))

    def test_forced_train_in_train(self):
        forced = ms.forced_ids(self.rows)
        self.assertEqual(len(forced), 10)
        self.assertTrue(set(forced) <= set(self.train), forced)

    def test_split_files_match_lists(self):
        for path, ids in ((os.path.join(DATA, "test_sections.jsonl"), self.test),
                          (os.path.join(DATA, "seed_sections.jsonl"), self.seed),
                          (os.path.join(INPUTS, "train_pool.jsonl"), self.train)):
            self.assertEqual({r["medicine_id"] for r in read_jsonl(path)}, set(ids), path)

    def test_test_set_size_and_coverage(self):
        rows = list(read_jsonl(os.path.join(DATA, "test_sections.jsonl")))
        self.assertTrue(ms.TEST_MIN <= len(rows) <= ms.TEST_MAX, len(rows))
        secs = {r["section"] for r in rows}
        self.assertTrue({"boxed_warning", "contraindications", "dosage"} <= secs)
        self.assertTrue(secs & ms.OTC_SECS)
        self.assertTrue(all(r["route"] != "INJECTION" for r in rows))

    def test_chunk_limits(self):
        self.assertTrue(all(40 <= len(r["text"]) <= 1200 for r in self.rows))


if __name__ == "__main__":
    unittest.main()
