"""Build the Phase 4 pilot review sheet: notes/review/phase4_pilot.html.

Run from the project root:  python -I scripts/make_phase4_review.py
Reads only; writes one HTML file.
"""
import html
import json
import random
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
FILTERED = ROOT / "notes" / "phase4" / "filtered"
POOL = ROOT / "data" / "inputs" / "train_pool.jsonl"
OUT = ROOT / "notes" / "review" / "phase4_pilot.html"
SEED = 20261208
N_EXPL = 10
N_Q_REFUSAL = 6
N_Q_ANSWER = 4
N_DROP = 5

LANG_NAMES = {"en": "English", "kn": "Kannada", "hi": "Hindi"}


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def pick(rows, n, rng, used):
    """Pick n rows, preferring sections not yet in `used`; then fill up."""
    cands = sorted(rows, key=lambda r: r["id"])
    rng.shuffle(cands)
    chosen = []
    for r in cands:
        if len(chosen) >= n:
            break
        if r["section"] not in used:
            chosen.append(r)
            used.add(r["section"])
    for r in cands:
        if len(chosen) >= n:
            break
        if r not in chosen:
            chosen.append(r)
    return chosen


def e(text):
    return html.escape("" if text is None else str(text), quote=True)


pool = {}
for row in read_jsonl(POOL):
    pool[row["id"]] = row


def label_html(chunk_id, fallback_medicine=""):
    p = pool.get(chunk_id)
    if p is None:
        return f"<b>{e(chunk_id)}</b>"
    head = f"{p.get('name_in', '')} · {p.get('section_title', '')}"
    return f"<b>{e(head)}</b><div class='small'>{e(p.get('text', ''))}</div>"


pilot_en = read_jsonl(FILTERED / "pilot_en.jsonl")
en_by_chunk = {}
for row in pilot_en:
    en_by_chunk.setdefault(row["chunk_id"], row)

pilot = {
    "kn": read_jsonl(FILTERED / "pilot_kn.jsonl"),
    "hi": read_jsonl(FILTERED / "pilot_hi.jsonl"),
}
refusal_rows = read_jsonl(FILTERED / "qpilot2_qpilot2_refusal_export.jsonl")
answer_rows = read_jsonl(FILTERED / "qpilot2_qpilot2_answer_export.jsonl")

SCORE_OPTIONS = "".join(
    f"<option value=''></option>" if s == "" else f"<option value='{s}'>{s}</option>"
    for s in ["", "1", "2", "3", "4", "5"]
)


def score_cells(row_id):
    return (
        f"<td><select aria-label='score'>{SCORE_OPTIONS}</select></td>"
        f"<td><input type='text' class='note' size='30' aria-label='note'></td>"
    )


def score_row_open(row_id):
    return f"<tr data-id='{e(row_id)}'>"


sections = {}
counts = {}

# ---- Section 1: Explanations ----
expl_parts = []
expl_count = 0
for lang in ["kn", "hi"]:
    kept = [r for r in pilot[lang] if r["keep"] is True]
    picks = pick(kept, N_EXPL, random.Random(SEED), set())
    expl_count += len(picks)
    rows_html = []
    for r in picks:
        en = en_by_chunk.get(r["chunk_id"])
        if en is None:
            en_cell = "-"
        else:
            if en["keep"]:
                verdict = "<span class='pass'>PASS</span>"
            else:
                verdict = "<span class='fail'>FAIL: " + e("; ".join(en["reasons"])) + "</span>"
            en_cell = f"<div class='pre'>{e(en['completion'])}</div><div>{verdict}</div>"
        rows_html.append(
            score_row_open(r["id"])
            + f"<td>{label_html(r['chunk_id'])}</td>"
            + f"<td>{en_cell}</td>"
            + f"<td class='pre lang-{lang}'>{e(r['completion'])}</td>"
            + score_cells(r["id"])
            + "</tr>"
        )
    expl_parts.append(
        f"<h3>{LANG_NAMES[lang]} explanations ({len(picks)})</h3>"
        "<table><thead><tr><th>Label</th><th>English (same chunk)</th>"
        f"<th>{LANG_NAMES[lang]} completion</th><th>Score</th><th>Note</th></tr></thead><tbody>"
        + "".join(rows_html)
        + "</tbody></table>"
    )

kept_en = [r for r in pilot_en if r["keep"] is True]
picks_en = pick(kept_en, N_EXPL, random.Random(SEED), set())
expl_count += len(picks_en)
rows_html = []
for r in picks_en:
    rows_html.append(
        score_row_open(r["id"])
        + f"<td>{label_html(r['chunk_id'])}</td>"
        + f"<td class='pre lang-en'>{e(r['completion'])}</td>"
        + score_cells(r["id"])
        + "</tr>"
    )
expl_parts.append(
    f"<h3>English explanations ({len(picks_en)})</h3>"
    "<table><thead><tr><th>Label</th><th>English completion</th>"
    "<th>Score</th><th>Note</th></tr></thead><tbody>"
    + "".join(rows_html)
    + "</tbody></table>"
)
sections["Explanations"] = "".join(expl_parts)
counts["Explanations"] = expl_count

# ---- Section 2: Question rows ----
q_parts = []
q_count = 0
for lang in ["en", "kn", "hi"]:
    ref_kept = [r for r in refusal_rows if r["lang"] == lang and r["keep"] is True]
    ans_kept = [r for r in answer_rows if r["lang"] == lang and r["keep"] is True]
    rng = random.Random(SEED)
    used = set()
    picks_ref = pick(ref_kept, N_Q_REFUSAL, rng, used)
    picks_ans = pick(ans_kept, N_Q_ANSWER, rng, used)
    picks = picks_ref + picks_ans
    q_count += len(picks)
    rows_html = []
    for r in picks:
        rows_html.append(
            score_row_open(r["id"])
            + f"<td>{label_html(r['chunk_id'])}</td>"
            + f"<td><b>{e(r['kind'])}</b><div class='pre'>{e(r['question'])}</div></td>"
            + f"<td class='pre lang-{lang}'>{e(r['completion'])}</td>"
            + score_cells(r["id"])
            + "</tr>"
        )
    q_parts.append(
        f"<h3>{LANG_NAMES[lang]} questions ({len(picks)}: "
        f"{len(picks_ref)} refusal, {len(picks_ans)} answer)</h3>"
        "<table><thead><tr><th>Label</th><th>Kind + question</th>"
        "<th>Completion</th><th>Score</th><th>Note</th></tr></thead><tbody>"
        + "".join(rows_html)
        + "</tbody></table>"
    )
sections["Question rows"] = "".join(q_parts)
counts["Question rows"] = q_count

# ---- Section 3: Dropped rows ----
d_parts = []
d_count = 0
for lang in ["en", "kn", "hi"]:
    src = pilot_en if lang == "en" else pilot[lang]
    dropped = [r for r in src if r["keep"] is False]
    picks = pick(dropped, N_DROP, random.Random(SEED), set())
    d_count += len(picks)
    rows_html = []
    for r in picks:
        rows_html.append(
            f"<tr><td>{label_html(r['chunk_id'])}</td>"
            f"<td class='pre lang-{lang}'>{e(r['completion'])}</td>"
            f"<td class='fail'>{e('; '.join(r['reasons']))}</td></tr>"
        )
    d_parts.append(
        f"<h3>{LANG_NAMES[lang]} dropped ({len(picks)})</h3>"
        "<table><thead><tr><th>Label</th><th>Completion</th><th>Reasons</th>"
        "</tr></thead><tbody>" + "".join(rows_html) + "</tbody></table>"
    )
sections["Dropped rows (for a look)"] = "".join(d_parts)
counts["Dropped rows (for a look)"] = d_count

# ---- Assemble HTML ----
CSS = """
body { font-family: system-ui, 'Noto Sans Kannada', 'Noto Sans Devanagari', sans-serif; margin: 16px; }
table { border-collapse: collapse; width: 100%; margin-bottom: 18px; }
th, td { border: 1px solid #ccc; padding: 6px; vertical-align: top; text-align: left; }
th { background: #f4f4f4; }
.pre { white-space: pre-wrap; }
.small { font-size: 0.8em; color: #444; white-space: pre-wrap; margin-top: 4px; }
.pass { color: green; font-weight: bold; }
.fail { color: red; font-weight: bold; }
.note { width: 100%; }
#out { width: 100%; font-family: monospace; }
"""

parts = [
    "<!DOCTYPE html>",
    "<html lang='en'><head>",
    "<meta charset='utf-8'>",
    "<title>Phase 4 pilot read</title>",
    f"<style>{CSS}</style>",
    "</head><body>",
    "<p><b>Phase 4 pilot read: score each row 1-5 for meaning + naturalness "
    "(5 = as good as gold). Note anything wrong.</b></p>",
]
for name, body in sections.items():
    parts.append(f"<h2>{e(name)}</h2>")
    parts.append(body)

parts.append(
    "<p><button type='button' onclick='copyScores()'>Copy my scores</button></p>"
    "<textarea id='out' rows='12' readonly></textarea>"
    "<script>"
    "function copyScores(){"
    "var lines=[];"
    "document.querySelectorAll('tr[data-id]').forEach(function(tr){"
    "var s=tr.querySelector('select');var n=tr.querySelector('input.note');"
    "lines.push((tr.getAttribute('data-id')+' '+(s?s.value:'')+' '+(n?n.value.trim():'')).replace(/\\s+$/,''));"
    "});"
    "var ta=document.getElementById('out');ta.value=lines.join('\\n');ta.select();"
    "if(navigator.clipboard&&navigator.clipboard.writeText){"
    "navigator.clipboard.writeText(ta.value).catch(function(){document.execCommand('copy');});"
    "}else{document.execCommand('copy');}"
    "}"
    "</script>"
)
parts.append("</body></html>")

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(parts) + "\n")

print("Rows per section:")
for name, n in counts.items():
    print(f"  {name}: {n}")
print(f"Total: {sum(counts.values())}")
print(f"Wrote {OUT} ({OUT.stat().st_size} bytes, exists={OUT.exists()})")
