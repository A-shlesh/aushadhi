"""Split medicines (never sections) into test / seed / train and write the split files (stdlib only).

  python -X utf8 -I scripts/make_splits.py           # writes splits (refuses to change a frozen test list)
  python -X utf8 -I scripts/make_splits.py --check   # only runs the overlap checks

Medicines that share a US name or a label (set_id) are kept together as one group, so no split can leak.
* test:  medicines drawn round-robin over NLEM therapeutic areas until ~110 chunks, with minimum counts per section
         type (boxed warning, contraindications, dosage, OTC Drug Facts). One chunk per (medicine, section): the
         first. Other chunks of test medicines are used nowhere. data/splits/test_medicines.txt is FROZEN once
         written: reruns reuse it.
* seed:  ~20 medicines (Rx and OTC, many section types) for Phase 2 gold explanations; first chunk per section.
* train: every other medicine, all chunks. data/splits/forced_train.txt medicines are always train.
"""
import csv
import os
import random
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, INPUTS, SPLITS, read_jsonl, write_jsonl  # noqa: E402

SEED = 20261205
TEST_MIN, TEST_MAX = 100, 120
TEST_NEEDS = {"boxed_warning": 8, "contraindications": 12, "dosage": 12, "otc": 20}
OTC_SECS = {"purpose", "directions", "do_not_use", "ask_doctor", "ask_doctor_or_pharmacist", "stop_use",
            "when_using", "pregnancy_breastfeeding", "otc_warnings"}
SEED_N, SEED_OTC = 20, 6

TEST_FILE = os.path.join(SPLITS, "test_medicines.txt")
SEED_FILE = os.path.join(SPLITS, "seed_medicines.txt")
TRAIN_FILE = os.path.join(SPLITS, "train_medicines.txt")


def read_list(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [ln.split("\t")[0].strip() for ln in f if ln.strip() and not ln.startswith("#")]


def write_list(path, header, ids, info):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(header.rstrip() + "\n")
        for m in ids:
            f.write(f"{m}\t{info[m]['name_in']}\t{info[m]['name_us']}\n")


def groups(rows):
    """Union-find over medicine_id, name_us and set_id -> {medicine_id: group id}."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for r in rows:
        a = find("m:" + r["medicine_id"])
        for k in ("u:" + r["name_us"], "s:" + r["set_id"]):
            parent[find(k)] = a
    return {r["medicine_id"]: find("m:" + r["medicine_id"]) for r in rows}


BAD_FLAGS = {"table", "refers_elsewhere"}


def first_chunks(rows):
    """Per section, the first chunk without table residue or 'refer to other labeling' (none -> section left out)."""
    out, done = [], set()
    for r in sorted(rows, key=lambda r: (r["section"], r["chunk_index"])):
        if r["section"] not in done and not BAD_FLAGS & set(r.get("flags", [])):
            out.append(r)
            done.add(r["section"])
    return sorted(out, key=lambda r: r["id"])


def kind(sec):
    return "otc" if sec in OTC_SECS else sec


def pick_test(cands, by_med, area):
    rng = random.Random(SEED)
    pool = sorted(cands)
    rng.shuffle(pool)
    chosen, have, used_areas = [], Counter(), Counter()
    total = 0
    while total < TEST_MIN and pool:
        def gain(m):
            secs = Counter(kind(r["section"]) for r in first_chunks(by_med[m]))
            need = sum(min(secs[k], max(0, v - have[k])) for k, v in TEST_NEEDS.items())
            n = len(first_chunks(by_med[m]))
            fits = total + n <= TEST_MAX
            return (fits, need > 0 and need, -used_areas[area[m]], need, -n)
        m = max(pool, key=gain)
        pool.remove(m)
        n = len(first_chunks(by_med[m]))
        if total + n > TEST_MAX:
            continue
        chosen.append(m)
        total += n
        used_areas[area[m]] += 1
        for r in first_chunks(by_med[m]):
            have[kind(r["section"])] += 1
    return chosen


def pick_seed(cands, by_med, info):
    rng = random.Random(SEED + 1)
    pool = sorted(cands)
    rng.shuffle(pool)
    otc = [m for m in pool if info[m]["rx_otc"] == "OTC"][:SEED_OTC]
    rx = [m for m in pool if info[m]["rx_otc"] == "Rx" and len({r["section"] for r in by_med[m]}) >= 5]
    return sorted(otc + rx[:SEED_N - len(otc)])


def check(test, seed, train, rows):
    """Zero overlap between splits by medicine_id, name_us and set_id; forced_train medicines in train."""
    by = {r["medicine_id"]: r for r in rows}
    errors = []
    sets = {"test": set(test), "seed": set(seed), "train": set(train)}
    for key in ("medicine_id", "name_us", "set_id"):
        vals = {s: {by[m][key] for m in ids if m in by} for s, ids in sets.items()}
        for a, b in (("test", "seed"), ("test", "train"), ("seed", "train")):
            inter = vals[a] & vals[b]
            if inter:
                errors.append(f"{a}/{b} share {key}: {sorted(inter)[:5]}")
    forced = forced_ids(rows)
    for m in forced:
        if m not in sets["train"]:
            errors.append(f"forced-train medicine not in train: {m}")
    return errors


def forced_ids(rows):
    names = {r["name_in"].lower(): r["medicine_id"] for r in rows}
    out = []
    for n in read_list(os.path.join(SPLITS, "forced_train.txt")):
        out.append(names.get(n.lower(), "MISSING:" + n))
    return out


def main():
    rows = list(read_jsonl(os.path.join(INPUTS, "sections_all.jsonl")))
    if "--check" in sys.argv:
        errs = check(read_list(TEST_FILE), read_list(SEED_FILE), read_list(TRAIN_FILE), rows)
        print("\n".join(errs) if errs else "overlap check OK")
        return 1 if errs else 0
    by_med = defaultdict(list)
    for r in rows:
        by_med[r["medicine_id"]].append(r)
    info = {m: rs[0] for m, rs in by_med.items()}
    with open(os.path.join(DATA, "nlem_2022.csv"), encoding="utf-8") as f:
        nlem = {r["nlem_no"]: r for r in csv.DictReader(f)}
    area = {m: nlem[info[m]["nlem_no"]]["section_numbers"].split(".")[0] for m in by_med}
    grp = groups(rows)
    members = defaultdict(set)
    for m, g in grp.items():
        members[g].add(m)
    forced = set(forced_ids(rows))
    blocked = {x for m in forced for x in members[grp.get(m, m)]}  # whole groups of forced medicines
    multi = {m for ms in members.values() if len(ms) > 1 for m in ms}  # shared US name/label -> train

    test = read_list(TEST_FILE)
    if test:
        print(f"test list is frozen ({len(test)} medicines), reusing it")
    else:
        cands = [m for m in by_med if m not in blocked and m not in multi]
        test = pick_test(cands, by_med, area)
        write_list(TEST_FILE, "# FROZEN test medicines (Phase 1, seed %d). Never train on these. "
                   "medicine_id<TAB>name_in<TAB>name_us" % SEED, sorted(test), info)
    seed_cands = [m for m in by_med if m not in blocked and m not in multi and m not in test]
    seed = pick_seed(seed_cands, by_med, info)
    train = sorted(m for m in by_med if m not in set(test) | set(seed))
    write_list(SEED_FILE, "# Seed medicines for Phase 2 gold explanations. medicine_id<TAB>name_in<TAB>name_us",
               seed, info)
    write_list(TRAIN_FILE, "# Train medicines (all other labelled NLEM medicines). medicine_id<TAB>name_in<TAB>name_us",
               train, info)
    ts = [r for m in sorted(test) for r in first_chunks(by_med[m])]
    ss = [r for m in seed for r in first_chunks(by_med[m])]
    tr = [r for m in train for r in by_med[m]]
    write_jsonl(os.path.join(DATA, "test_sections.jsonl"), ts)
    write_jsonl(os.path.join(DATA, "seed_sections.jsonl"), ss)
    write_jsonl(os.path.join(INPUTS, "train_pool.jsonl"), tr)
    for name, part in (("test", ts), ("seed", ss), ("train", tr)):
        c = Counter(kind(r["section"]) for r in part)
        print(f"{name}: {len({r['medicine_id'] for r in part})} medicines, {len(part)} chunks; "
              f"boxed {c['boxed_warning']}, contra {c['contraindications']}, dosage {c['dosage']}, otc {c['otc']}")
    errs = check(test, seed, train, rows)
    print("\n".join(errs) if errs else "overlap check OK")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
