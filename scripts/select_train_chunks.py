"""Phase 4: pick the train chunks to explain, and a 100-chunk pilot subset.

  python -I scripts/select_train_chunks.py   -> data/train/selection.jsonl (ids + section + medicine + pilot flag)

Rules
  - Train medicines only (data/splits/train_medicines.txt); never seed or test medicines; never framycetin.
  - Skip chunks with any quality flag (table, trial_data, animal_data, refers_elsewhere).
  - Balance sections: every OTC chunk, every boxed warning and contraindication chunk, caps on the big
    sections (warnings, side effects), plenty of dosage.
  - Inside a section, spread over medicines: round-robin over medicines (shuffled with SEED), first chunk of a
    section before later chunks, so as many medicines as possible are covered.
  - Pilot: 100 chunks from the selection, same section mix, one chunk per medicine where possible.
"""
import os
import random
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, INPUTS, SPLITS, read_jsonl, write_jsonl  # noqa: E402

SEED = 20261208
FLAGS_SKIP = {"table", "trial_data", "animal_data", "refers_elsewhere"}
SKIP_MEDICINES = {"framycetin"}
OTC_SECTIONS = {"purpose", "directions", "do_not_use", "ask_doctor", "ask_doctor_or_pharmacist", "stop_use",
                "when_using", "pregnancy_breastfeeding", "otc_warnings"}
# None = take every clean chunk
CAPS = {"boxed_warning": None, "contraindications": None, "dosage": 300, "uses": 200, "warnings": 260,
        "side_effects": 160, "overdose": 110, "children": 90, "pregnancy": 70}
PILOT_N = 100
OUT = os.path.join(DATA, "train", "selection.jsonl")


def med_ids(name):
    with open(os.path.join(SPLITS, name), encoding="utf-8") as f:
        return {l.split("\t")[0] for l in f if l.strip() and not l.startswith("#")}


def spread(rows, n, rng):
    """Round-robin over medicines: every medicine's first pick before anyone's second."""
    by_med = defaultdict(list)
    for r in rows:
        by_med[r["medicine_id"]].append(r)
    for v in by_med.values():
        rng.shuffle(v)
        v.sort(key=lambda r: r["chunk_index"] > 0)  # stable: chunk 0 first, rest shuffled
    meds = sorted(by_med)
    rng.shuffle(meds)
    out = []
    while len(out) < n and any(by_med.values()):
        for m in meds:
            if by_med[m] and len(out) < n:
                out.append(by_med[m].pop(0))
    return out


def main():
    rng = random.Random(SEED)
    train, seed, test = med_ids("train_medicines.txt"), med_ids("seed_medicines.txt"), med_ids("test_medicines.txt")
    assert not (train & (seed | test)), "split overlap"
    pool = list(read_jsonl(os.path.join(INPUTS, "train_pool.jsonl")))
    clean = [r for r in pool if not (set(r.get("flags") or []) & FLAGS_SKIP) and r["medicine_id"] not in SKIP_MEDICINES]
    assert all(r["medicine_id"] in train for r in clean)
    by_sec = defaultdict(list)
    for r in clean:
        by_sec[r["section"]].append(r)
    picked = []
    for sec in sorted(by_sec):
        rows = by_sec[sec]
        cap = None if sec in OTC_SECTIONS else CAPS[sec]
        picked += rows if cap is None or cap >= len(rows) else spread(rows, cap, rng)
    picked.sort(key=lambda r: r["id"])

    # pilot: proportional per section (at least 1 per section group), one chunk per medicine where possible
    by_sec_p = defaultdict(list)
    for r in picked:
        by_sec_p["otc" if r["section"] in OTC_SECTIONS else r["section"]].append(r)
    quota = {s: max(1, round(PILOT_N * len(v) / len(picked))) for s, v in by_sec_p.items()}
    while sum(quota.values()) > PILOT_N:
        quota[max(quota, key=quota.get)] -= 1
    while sum(quota.values()) < PILOT_N:
        quota[max(quota, key=quota.get)] += 1
    used_meds, pilot = Counter(), set()
    for s in sorted(by_sec_p):
        rows = sorted(by_sec_p[s], key=lambda r: r["id"])
        rng.shuffle(rows)
        rows.sort(key=lambda r: used_meds[r["medicine_id"]])  # unused medicines first
        for r in rows[:quota[s]]:
            pilot.add(r["id"])
            used_meds[r["medicine_id"]] += 1

    out = [{"id": r["id"], "medicine_id": r["medicine_id"], "section": r["section"], "rx_otc": r["rx_otc"],
            "chars": len(r["text"]), "pilot": r["id"] in pilot} for r in picked]
    write_jsonl(OUT, out)
    print(f"seed {SEED} | clean pool {len(clean)} chunks / {len({r['medicine_id'] for r in clean})} medicines")
    print(f"selected {len(out)} chunks / {len({r['medicine_id'] for r in out})} medicines -> {OUT}")
    print("by section:", dict(Counter(r["section"] for r in out).most_common()))
    print("Rx/OTC:", dict(Counter(r["rx_otc"] for r in out)))
    print(f"pilot {len(pilot)} chunks / {len(used_meds)} medicines:",
          dict(Counter(r["section"] for r in out if r["pilot"]).most_common()))


if __name__ == "__main__":
    main()
