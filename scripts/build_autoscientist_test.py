"""Build a tiny AutoScientist test set from the reviewed gold + refusal rows (seed medicines only).

Writes to notes/autoscientist_test/ (git-ignored):
  train_test.csv / val_test.csv     columns: prompt, completion (prompt = system prompt + blank line + user message)
  train_test.jsonl / val_test.jsonl chat: {"messages": [system, user, assistant]}
  all_test.csv / all_test.jsonl     train + val in one file, for uploads without a validation slot
Validation = whole medicines (VAL_MEDICINES), never single rows.
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = [ROOT / "data/gold/gold_explanations.jsonl", ROOT / "data/gold/refusals.jsonl"]
FROZEN = ROOT / "prompts/system.txt"
DRAFT = ROOT / "eval/smoke/system_draft.txt"
OUT = ROOT / "notes/autoscientist_test"
VAL_MEDICINES = {"ramipril", "medroxyprogesterone"}


def medicine(row):
    return row["chunk_id"].split(".")[0]


def load_test_medicines():
    path = ROOT / "data/splits/test_medicines.txt"
    return {line.split("\t")[0] for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")}


def main():
    sys_path = FROZEN if FROZEN.exists() else DRAFT
    system = sys_path.read_text(encoding="utf-8").strip()
    rows = [json.loads(l) for src in SOURCES for l in src.read_text(encoding="utf-8").splitlines() if l.strip()]
    bad = {medicine(r) for r in rows} & load_test_medicines()
    assert not bad, f"test medicines in gold: {bad}"

    splits = {"train": [r for r in rows if medicine(r) not in VAL_MEDICINES],
              "val": [r for r in rows if medicine(r) in VAL_MEDICINES]}
    splits["all"] = splits["train"] + splits["val"]
    OUT.mkdir(parents=True, exist_ok=True)
    for name, part in splits.items():
        with open(OUT / f"{name}_test.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["prompt", "completion"])
            for r in part:
                w.writerow([f"{system}\n\n{r['prompt']}", r["completion"]])
        with open(OUT / f"{name}_test.jsonl", "w", encoding="utf-8") as f:
            for r in part:
                msgs = [{"role": "system", "content": system}, {"role": "user", "content": r["prompt"]},
                        {"role": "assistant", "content": r["completion"]}]
                f.write(json.dumps({"messages": msgs}, ensure_ascii=False) + "\n")
    print(f"system prompt: {sys_path.relative_to(ROOT)}")
    print({k: len(v) for k, v in splits.items()}, "val medicines:", sorted(VAL_MEDICINES))


if __name__ == "__main__":
    main()
