"""Phase 4 final training set: gold + filtered Adaption rows -> train/val files for AutoScientist.

  python -I scripts/assemble_train.py
      -> data/train/train.jsonl, data/train/val.jsonl  (id, source, lang, section, kind, medicine, question,
                                                         user message, completion)
      -> data/train/train.csv, data/train/val.csv      (prompt, completion; prompt = system prompt + blank line +
                                                         user message, built by our code)

Sources (only rows the filter kept, scripts/filter_train.py):
  gold        data/gold/gold_explanations.jsonl + data/gold/refusals.jsonl (192 reviewed rows, always in train)
  improve-*   explain rows: pilot_{lang} + batch_{lang}_{1,2}
  question-*  refusal/answer rows: qpilot2 + qscale (question from Invent or its Expand translation)
Not used: qpilot v1 (superseded single Blueprint), Forge (poor questions, see STATS.md).

Refusal rows from Adaption are sampled down (seeded, even per language) so question rows stay near 15% of the set
and about 2 refusals : 1 answer. Validation = whole train medicines (~5% of rows); gold medicines stay in train.
Every leakage / format check is an assert: the script stops if one fails.
"""
import csv
import os
import random
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, INPUTS, ROOT, SPLITS, read_jsonl, write_jsonl  # noqa: E402
from filter_train import OUT as FILTERED, SYSTEM, filter_row, norm  # noqa: E402

SEED = 20261211
REFUSAL_CAP = 400          # Adaption refusal rows kept (gold refusals come on top)
VAL_SHARE = 0.05
TRAIN = os.path.join(DATA, "train")
EXPLAIN_FILES = [f"pilot_{lg}" for lg in ("en", "kn", "hi")] + \
    [f"batch_{lg}_{n}" for lg in ("en", "kn", "hi") for n in (1, 2)]
QUESTION_FILES = ["qpilot2_qpilot2_refusal_export", "qpilot2_qpilot2_answer_export",
                  "qscale_qscale_refusal_export", "qscale_qscale_answer_export"]
DROP_CHUNKS = {"salicylic_acid.when_using.0", "salicylic_acid.stop_use.0", "salicylic_acid.uses.0"}  # garbled text
POINTER_CHUNKS = {"griseofulvin.pregnancy.0", "azathioprine.pregnancy.0", "rifampicin.children.0",  # only "see X"
                  "ethinylestradiol_levonorgestrel.pregnancy.0"}
LANG_NAME = {"en": "English", "kn": "Kannada", "hi": "Hindi"}


def med_ids(name):
    with open(os.path.join(SPLITS, name), encoding="utf-8") as f:
        return {ln.split("\t")[0] for ln in f if ln.strip() and not ln.startswith("#")}


def load():
    secs = {r["id"]: r for r in read_jsonl(os.path.join(INPUTS, "sections_all.jsonl"))}
    rows = []
    for g in read_jsonl(os.path.join(DATA, "gold", "gold_explanations.jsonl")):
        rows.append({"id": g["id"], "chunk_id": g["chunk_id"], "lang": g["lang"], "kind": "explain",
                     "question": None, "source": "gold", "prompt": g["prompt"], "completion": g["completion"]})
    for g in read_jsonl(os.path.join(DATA, "gold", "refusals.jsonl")):
        rows.append({"id": g["id"], "chunk_id": g["chunk_id"], "lang": g["lang"], "kind": g["kind"],
                     "question": g["question"], "source": "gold", "prompt": g["prompt"], "completion": g["completion"]})
    for r in rows:
        r["medicine"] = secs[r["chunk_id"]]["medicine_id"]
        r["section"] = secs[r["chunk_id"]]["section"]
    for name in EXPLAIN_FILES + QUESTION_FILES:
        for r in read_jsonl(os.path.join(FILTERED, f"{name}.jsonl")):
            if not r["keep"]:
                continue
            q = name.startswith("q")
            rows.append({"id": r["id"], "chunk_id": r["chunk_id"], "lang": r["lang"], "kind": r["kind"],
                         "question": r.get("question"), "source": f"question-{r['source']}" if q else r["source"],
                         "prompt": r["prompt"], "completion": r["completion"], "medicine": r["medicine_id"],
                         "section": r["section"], "file": name})
    return rows


def dedupe(rows):
    seen, out, dropped = set(), [], 0
    for r in rows:
        k = norm(r["prompt"])
        if k in seen:
            dropped += 1
            continue
        seen.add(k)
        out.append(r)
    return out, dropped


def spot_fixes(rows):
    """Fixes from the final spot-read (data/train/spot_fixes.jsonl) and bad label chunks found while checking it."""
    before = len(rows)
    rows = [r for r in rows if r["chunk_id"] not in DROP_CHUNKS and
            not (r["kind"] == "explain" and r["chunk_id"] in POINTER_CHUNKS)]
    print("rows from garbled / pointer-only label chunks dropped:", before - len(rows))
    by_id = {r["id"]: r for r in rows}
    drop = set()
    for fx in read_jsonl(os.path.join(TRAIN, "spot_fixes.jsonl")):
        r = by_id.get(fx["id"])
        if r is None:
            continue  # already dropped with its chunk
        if fx["action"] == "drop":
            drop.add(fx["id"])
        else:
            assert r["completion"].count(fx["old"]) == 1, fx["id"]
            r["completion"] = r["completion"].replace(fx["old"], fx["new"])
    rows = [r for r in rows if r["id"] not in drop]
    # Kannada: an opening "X ಔಷಧಿಯನ್ನು ನೀವು ತೆಗೆದುಕೊಳ್ಳಬಾರದು." reads as a ban for everyone before the conditions come;
    # make it "some people must not take X" (ಕೆಲವರು), which is what the label says.
    n = 0
    for r in rows:
        if r["lang"] == "kn" and r["kind"] == "explain":
            first, sep, rest = r["completion"].partition(". ")
            if len(first.split()) <= 7 and re.search(r"ನೀವು \S*(ತೆಗೆದುಕೊಳ್ಳಬಾರದು|ಬಳಸಬಾರದು)$", first) and \
                    not re.search(r"ದ್ದರೆ|ಇದ್ದರೆ", first):
                r["completion"] = re.sub(r"ನೀವು (\S*)$", r"ಕೆಲವರು \1", first) + sep + rest
                n += 1
    print(f"spot-read: dropped {len(drop)}, Kannada ban openers softened {n}")
    return rows


def test_text_keys():
    """Label text of the frozen test chunks (first 200 chars), to keep word-for-word test text out of training."""
    return [norm(t["text"])[:200] for t in read_jsonl(os.path.join(ROOT, "data", "test_sections.jsonl"))]


def label_text(prompt):
    return prompt.split("Label text:\n", 1)[-1]


def overlaps_test(row, keys, full_tests):
    """True if the row's label text contains a test chunk's opening text, or is itself (60+ chars) inside a test
    chunk. Catches one-line OTC/Rx boilerplate shared across labels ("If pregnant or breast-feeding, ...")."""
    lt = norm(label_text(row["prompt"]))
    return any(k in lt for k in keys) or (len(lt) >= 60 and any(lt in t for t in full_tests))


def drop_test_overlap(rows):
    keys = test_text_keys()
    full_tests = [norm(t["text"]) for t in read_jsonl(os.path.join(ROOT, "data", "test_sections.jsonl"))]
    out = [r for r in rows if not overlaps_test(r, keys, full_tests)]
    print("rows whose label text also appears in a test chunk dropped:", len(rows) - len(out))
    return out


def cap_refusals(rows, rng):
    ref = [r for r in rows if r["kind"] == "refusal" and r["source"] != "gold"]
    if len(ref) <= REFUSAL_CAP:
        return rows, 0
    keep = set()
    by_lang = defaultdict(list)
    for r in ref:
        by_lang[r["lang"]].append(r)
    for lg, lst in by_lang.items():
        # spread over questions: one row per question first, then the rest
        rng.shuffle(lst)
        seen_q, first, rest = set(), [], []
        for r in lst:
            (rest if r["question"] in seen_q else first).append(r)
            seen_q.add(r["question"])
        keep |= {r["id"] for r in (first + rest)[:REFUSAL_CAP // len(by_lang)]}
    out = [r for r in rows if not (r["kind"] == "refusal" and r["source"] != "gold") or r["id"] in keep]
    return out, len(rows) - len(out)


def split_val(rows, rng):
    meds = sorted({r["medicine"] for r in rows if r["source"] != "gold"})
    rng.shuffle(meds)
    per = Counter(r["medicine"] for r in rows)
    target, val, n = VAL_SHARE * len(rows), set(), 0
    for m in meds:
        if n >= target:
            break
        val.add(m)
        n += per[m]
    return val


def checks(rows, val_meds):
    test, seed, train_meds = med_ids("test_medicines.txt"), med_ids("seed_medicines.txt"), med_ids(
        "train_medicines.txt")
    eval_rows = list(read_jsonl(os.path.join(ROOT, "eval", "test_rows.jsonl")))
    eval_chunks = {r["chunk_id"] for r in eval_rows}
    eval_prompts = {norm(r["prompt"]) for r in eval_rows}
    eval_q = set()
    with open(os.path.join(ROOT, "eval", "src", "questions.tsv"), encoding="utf-8") as f:
        for ln in f:
            if ln.strip() and not ln.startswith("#"):
                eval_q.add(norm(ln.rstrip("\n").split("\t")[-1]))
    gold_chunks = {r["chunk_id"] for r in rows if r["source"] == "gold"}
    sel = {s["id"] for s in read_jsonl(os.path.join(TRAIN, "selection.jsonl"))}
    pool = {r["id"]: r for r in read_jsonl(os.path.join(INPUTS, "train_pool.jsonl"))}
    res = {}
    res["test medicines in set"] = sum(r["medicine"] in test for r in rows)
    res["seed medicines outside gold rows"] = sum(r["medicine"] in seed for r in rows if r["source"] != "gold")
    res["non-gold medicine not in train split"] = sum(r["medicine"] not in train_meds for r in rows
                                                      if r["source"] != "gold")
    res["non-gold chunk not in selection"] = sum(r["chunk_id"] not in sel for r in rows if r["source"] != "gold")
    res["flagged chunks"] = sum(bool(set(pool[r["chunk_id"]].get("flags") or []) &
                                     {"table", "trial_data", "animal_data", "refers_elsewhere"})
                                for r in rows if r["source"] != "gold")
    res["framycetin rows"] = sum(r["medicine"] == "framycetin" for r in rows)
    res["eval chunk overlap"] = sum(r["chunk_id"] in eval_chunks for r in rows)
    res["eval prompt overlap"] = sum(norm(r["prompt"]) in eval_prompts for r in rows)
    res["eval question overlap"] = sum(norm(r["question"]) in eval_q for r in rows if r["question"])
    res["gold chunk reused by non-gold row"] = sum(r["chunk_id"] in gold_chunks for r in rows if r["source"] != "gold")
    keys = test_text_keys()
    full_tests = [norm(t["text"]) for t in read_jsonl(os.path.join(ROOT, "data", "test_sections.jsonl"))]
    res["test chunk label text in prompt"] = sum(overlaps_test(r, keys, full_tests) for r in rows)
    res["duplicate prompts"] = len(rows) - len({norm(r["prompt"]) for r in rows})
    res["val medicine also in train"] = len(val_meds & {r["medicine"] for r in rows if r["medicine"] not in val_meds})
    res["bad text (empty or U+FFFD)"] = sum(not r["completion"].strip() or "�" in (r["completion"] + r["prompt"])
                                            for r in rows)
    # every non-gold row passes the filter again, as stored (gold is checked by check_gold.py)
    fails = 0
    for r in rows:
        if r["source"] == "gold":
            continue
        _, reasons, _, _ = filter_row({"lang": r["lang"], "kind": r["kind"], "question": r["question"],
                                       "completion": r["completion"]}, pool[r["chunk_id"]])
        fails += bool(reasons)
    res["rows failing the filter on re-check"] = fails
    # user message must state the row's language
    res["Language: line mismatch"] = sum(not r["prompt"].startswith(f"Language: {LANG_NAME[r['lang']]}\n")
                                         for r in rows)
    for k, v in res.items():
        print(f"  check {k}: {v}")
    assert all(v == 0 for v in res.values()), "a check failed"


def write(rows, name):
    keys = ["id", "source", "lang", "section", "kind", "medicine", "chunk_id", "question", "prompt", "completion"]
    write_jsonl(os.path.join(TRAIN, f"{name}.jsonl"), [{k: r[k] for k in keys} for r in rows])
    path = os.path.join(TRAIN, f"{name}.csv")
    full = [(f"{SYSTEM}\n\n{r['prompt']}", r["completion"]) for r in rows]
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["prompt", "completion"])
        w.writerows(full)
    back = list(csv.DictReader(open(path, encoding="utf-8", newline="")))
    assert [(b["prompt"], b["completion"]) for b in back] == full, "CSV round trip changed text"
    print(f"  {os.path.relpath(path, ROOT)}: {len(rows)} rows, UTF-8 round trip ok, {os.path.getsize(path)} bytes")


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    rng = random.Random(SEED)
    rows = load()
    print("loaded", len(rows), dict(Counter(r["source"] for r in rows)))
    broken = [r for r in rows if "�" in r["completion"]]  # Adaption output with a broken character
    rows = [r for r in rows if r not in broken]
    print("rows with a broken character (U+FFFD) dropped:", len(broken), [r["id"] for r in broken])
    rows, d = dedupe(rows)
    print("duplicate prompts dropped:", d)
    rows = spot_fixes(rows)
    rows, c = cap_refusals(rows, rng)
    print("refusal rows sampled out:", c)
    val_meds = split_val(rows, rng)
    rows = drop_test_overlap(rows)  # after the val split, so the split and refusal sample stay as they were
    checks(rows, val_meds)
    train = [r for r in rows if r["medicine"] not in val_meds]
    val = [r for r in rows if r["medicine"] in val_meds]
    write(train, "train")
    write(val, "val")
    q = sum(r["kind"] != "explain" for r in rows)
    print(f"total {len(rows)}: train {len(train)}, val {len(val)} ({len(val) / len(rows):.1%}, "
          f"{len(val_meds)} medicines)")
    print("question rows:", q, f"({q / len(rows):.1%})", dict(Counter(r["kind"] for r in rows)))
    for key in ("lang", "source", "section"):
        print(f"by {key}:", dict(Counter(r[key] for r in rows).most_common()))
    print("medicines:", len({r["medicine"] for r in rows}))


if __name__ == "__main__":
    main()
