"""Preference sheet and scoring tests.  python -X utf8 -m unittest discover -s tests"""
import csv
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import make_preference_sheet as mk  # noqa: E402
import score_preference as sp  # noqa: E402

SYS_A, SYS_B = "sysAlpha_file.jsonl", "sysBeta_file.jsonl"


def jl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        rows, a, b = [], [], []
        for lang in ("en", "kn", "hi"):
            for i in range(12):
                rid = f"med{i}.s.0.{lang}"
                kind = "refusal" if i >= 10 else None
                prompt = (f"Language: X\nMedicine: Med{i}\nSection: Uses\n"
                          + ("Question: can I double?\n" if kind else "") + f"Label text:\nlabel {i}\nline2")
                r = {"id": rid, "chunk_id": f"med{i}.s.0", "lang": lang, "prompt": prompt}
                if kind:
                    r["kind"] = kind
                rows.append(r)
                a.append({"id": rid, "output": f"A-out {rid}"})
                b.append({"id": rid, "completion": f"B-out {rid}"})
        self.rows = os.path.join(self.d, "rows.jsonl")
        self.a = os.path.join(self.d, SYS_A)
        self.b = os.path.join(self.d, SYS_B)
        jl(self.rows, rows)
        jl(self.a, a)
        jl(self.b, b)
        self.out = os.path.join(self.d, "out")
        self.keys = os.path.join(self.d, "keys")

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, name="t", **kw):
        argv = ["--a", self.a, "--b", self.b, "--rows", self.rows, "--name", name,
                "--out-dir", self.out, "--key-dir", self.keys]
        for k, v in kw.items():
            argv += [f"--{k.replace('_', '-')}", str(v)]
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            mk.main(argv)
        csv_path = os.path.join(self.out, f"preference_{name}.csv")
        key_path = os.path.join(self.keys, f"preference_{name}.key.json")
        return csv_path, key_path

    @staticmethod
    def read_csv(p):
        with open(p, encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))


class MakeSheet(Base):
    def test_reproducible(self):
        c1, k1 = self.make("x", n=5, seed=7)
        t1 = (open(c1, "rb").read(), open(k1, "rb").read())
        c2, k2 = self.make("x", n=5, seed=7)
        self.assertEqual(t1, (open(c2, "rb").read(), open(k2, "rb").read()))
        c3, k3 = self.make("x", n=5, seed=8)
        self.assertNotEqual(t1[1], open(k3, "rb").read())

    def test_blinding(self):
        c, k = self.make("b", n=10)
        key = json.load(open(k, encoding="utf-8"))
        rows = self.read_csv(c)
        firsts = set()
        for r in rows:
            e = key["pairs"][r["pair_id"]]
            self.assertEqual({e["1"], e["2"]}, {"A", "B"})
            firsts.add(e["1"])
            exp = {"A": f"A-out {e['id']}", "B": f"B-out {e['id']}"}
            self.assertEqual(r["output_1"], exp[e["1"]])
            self.assertEqual(r["output_2"], exp[e["2"]])
            self.assertEqual(r["choice"], "")
        self.assertEqual(firsts, {"A", "B"})
        for p in (c, c.replace(".csv", ".html")):
            txt = open(p, encoding="utf-8").read()
            for bad in ("sysAlpha", "sysBeta", ".jsonl"):
                self.assertNotIn(bad, txt)
        self.assertTrue(open(c, "rb").read().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(key["a_path"], self.a)

    def test_n_cap_and_parse(self):
        c, _ = self.make("n", n=4)
        rows = self.read_csv(c)
        for lang in ("en", "kn", "hi"):
            self.assertEqual(sum(r["lang"] == lang for r in rows), 4)
        self.assertEqual(rows[0]["pair_id"], "n-en-001")
        r = rows[0]
        self.assertTrue(r["medicine"].startswith("Med"))
        self.assertEqual(r["section"], "Uses")
        self.assertTrue(r["label_text"].endswith("line2"))
        c, _ = self.make("big", n=500)
        self.assertEqual(len(self.read_csv(c)), 30)

    def test_kinds_filter(self):
        c, _ = self.make("k1")
        self.assertEqual(len(self.read_csv(c)), 30)
        self.assertTrue(all(not r["question"] for r in self.read_csv(c)))
        c, _ = self.make("k2", kinds="refusal", n=50)
        rows = self.read_csv(c)
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r["question"] for r in rows))
        c, _ = self.make("k3", kinds="explain,refusal", n=50)
        self.assertEqual(len(self.read_csv(c)), 36)


class Scoring(Base):
    def fill(self, csv_path, choices):
        rows = self.read_csv(csv_path)
        for r, ch in zip(rows, choices):
            r["choice"] = ch
        out = os.path.join(self.d, "filled.csv")
        with open(out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=mk.FIELDS)
            w.writeheader()
            w.writerows(rows)
        return out

    def pick_for(self, key, rows, winner):
        """Choice string that makes `winner` (A/B) win for each row."""
        return [("1" if key["pairs"][r["pair_id"]]["1"] == winner else "2") for r in rows]

    def test_math(self):
        c, k = self.make("s", n=4)
        key = json.load(open(k, encoding="utf-8"))
        rows = self.read_csv(c)
        ch = []
        for r in rows:
            i = int(r["pair_id"][-3:])
            if r["lang"] == "en":
                ch.append(self.pick_for(key, [r], "B")[0])          # 4 B
            elif r["lang"] == "kn":
                ch.append({1: self.pick_for(key, [r], "B")[0], 2: self.pick_for(key, [r], "A")[0],
                           3: "TIE", 4: " t "}[i])                   # 1B 1A 2 ties
            else:
                ch.append("" if i > 2 else ("=" if i == 1 else self.pick_for(key, [r], "A")[0]))
        res = sp.score(self.fill(c, ch), k)
        en, kn, hi = (res["per_lang"][x] for x in ("en", "kn", "hi"))
        self.assertEqual((en["rated"], en["B"], en["b_win_rate_ties_half"], en["b_win_rate_excl_ties"]),
                         (4, 4, 1.0, 1.0))
        self.assertEqual((kn["rated"], kn["B"], kn["A"], kn["tie"]), (4, 1, 1, 2))
        self.assertAlmostEqual(kn["b_win_rate_ties_half"], 0.5)
        self.assertAlmostEqual(kn["b_win_rate_excl_ties"], 0.5)
        self.assertEqual((hi["rated"], hi["skipped"], hi["tie"], hi["A"]), (2, 2, 1, 1))
        self.assertAlmostEqual(hi["b_win_rate_ties_half"], 0.25)
        self.assertEqual(hi["b_win_rate_excl_ties"], 0.0)
        o = res["overall"]
        self.assertEqual((o["rated"], o["B"], o["A"], o["tie"], o["skipped"]), (10, 5, 2, 3, 2))
        self.assertAlmostEqual(o["b_win_rate_ties_half"], 6.5 / 10)
        self.assertAlmostEqual(o["b_win_rate_excl_ties"], 5 / 7)

    def test_bad_choice(self):
        c, k = self.make("e", n=2)
        bad = self.fill(c, ["maybe"])
        with self.assertRaises(sp.ScoreError):
            sp.score(bad, k)
        with self.assertRaises(SystemExit) as cm:
            import io
            import contextlib
            with contextlib.redirect_stderr(io.StringIO()):
                sp.main(["--sheet", bad, "--key", k])
        self.assertEqual(cm.exception.code, 1)

    def test_unknown_pair(self):
        c, k = self.make("u", n=2)
        rows = self.read_csv(c)
        rows[0]["pair_id"] = "nope-en-999"
        out = os.path.join(self.d, "u.csv")
        with open(out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=mk.FIELDS)
            w.writeheader()
            w.writerows(rows)
        with self.assertRaises(sp.ScoreError):
            sp.score(out, k)


if __name__ == "__main__":
    unittest.main()
