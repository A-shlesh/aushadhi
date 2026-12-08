"""Build the Phase 4 final review sheet: notes/review/phase4_final.html.

Samples 20 rows per language from data/train/train.jsonl (16 explain,
3 refusal, 1 answer; gold rows excluded), numbers them 1..60 and writes one
self-contained HTML file with a score select and a note box per row.

Run from the project root:  python -I scripts/make_phase4_final_review.py
Reads only data/train/train.jsonl; writes one HTML file.
"""
import html
import json
import random
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
TRAIN = ROOT / "data" / "train" / "train.jsonl"
OUT = ROOT / "notes" / "review" / "phase4_final.html"
SEED = 20261212
LANGS = ["en", "kn", "hi"]
LANG_NAMES = {"en": "English", "kn": "Kannada", "hi": "Hindi"}
KIND_ORDER = {"explain": 0, "refusal": 1, "answer": 2}
N_BY_KIND = {"explain": 16, "refusal": 3, "answer": 1}
SCORES = ["", "OK", "Minor issue", "Wrong / drop"]
LABEL_MARKER = "Label text:\n"


def e(text):
    return html.escape("" if text is None else str(text), quote=True)


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def pick_explain(cands, n, rng):
    """Pick n explain rows, preferring new sections and new medicines."""
    cands = sorted(cands, key=lambda r: r["id"])
    rng.shuffle(cands)
    chosen, chosen_ids = [], set()
    used_sec, used_med = set(), set()
    # Pass 1: new section and new medicine. Pass 2: new medicine only. Pass 3: fill.
    for need_sec, need_med in ((True, True), (False, True), (False, False)):
        for r in cands:
            if len(chosen) >= n:
                break
            if r["id"] in chosen_ids:
                continue
            if need_sec and r["section"] in used_sec:
                continue
            if need_med and r["medicine"] in used_med:
                continue
            chosen.append(r)
            chosen_ids.add(r["id"])
            used_sec.add(r["section"])
            used_med.add(r["medicine"])
    return chosen


def pick_plain(cands, n, rng):
    cands = sorted(cands, key=lambda r: r["id"])
    rng.shuffle(cands)
    return cands[:n]


def label_text(prompt):
    if LABEL_MARKER in prompt:
        return prompt.split(LABEL_MARKER, 1)[1].rstrip("\n")
    return prompt


rows = read_jsonl(TRAIN)
rng = random.Random(SEED)

picked = []
for lang in LANGS:
    pool = [r for r in rows if r["lang"] == lang and r["source"] != "gold"]
    for kind in ["explain", "refusal", "answer"]:
        cands = [r for r in pool if r["kind"] == kind]
        if kind == "explain":
            chosen = pick_explain(cands, N_BY_KIND[kind], rng)
        else:
            chosen = pick_plain(cands, N_BY_KIND[kind], rng)
        if len(chosen) < N_BY_KIND[kind]:
            raise SystemExit(f"Not enough {lang} {kind} rows: {len(chosen)}")
        picked.extend(chosen)

picked.sort(key=lambda r: (LANGS.index(r["lang"]), KIND_ORDER[r["kind"]], r["id"]))
assert len(picked) == 60, len(picked)

SCORE_OPTIONS = "".join(
    f"<option value='{e(s)}'></option>" if s == "" else f"<option value='{e(s)}'>{e(s)}</option>"
    for s in SCORES
)

blocks = []
for num, r in enumerate(picked, start=1):
    lang = r["lang"]
    q_html = ""
    if r.get("question") is not None:
        q_html = (
            f"<div class='field-h'>Question</div>"
            f"<div class='question' lang='{lang}'>{e(r['question'])}</div>"
        )
    blocks.append(
        f"<section class='rowblock' data-num='{num}' data-id='{e(r['id'])}'>"
        f"<h3><span class='num'>{num}.</span> <code>{e(r['id'])}</code></h3>"
        f"<p class='meta'>Language: <b>{LANG_NAMES[lang]}</b> ({e(lang)}) · "
        f"Kind: <b>{e(r['kind'])}</b> · Section: {e(r['section'])} · "
        f"Medicine: {e(r['medicine'])} · Source: {e(r['source'])}</p>"
        f"{q_html}"
        f"<div class='field-h'>Label text</div>"
        f"<pre class='label' lang='{lang}'>{e(label_text(r['prompt']))}</pre>"
        f"<div class='field-h'>Completion</div>"
        f"<div class='completion' lang='{lang}'>{e(r['completion'])}</div>"
        f"<div class='scoring'>"
        f"<label>Score <select aria-label='score'>{SCORE_OPTIONS}</select></label> "
        f"<label>Note <input type='text' class='note' size='50' aria-label='note'></label>"
        f"</div>"
        f"</section>"
    )

CSS = """
body { font-family: system-ui, 'Noto Sans Kannada', 'Noto Sans Devanagari', sans-serif; margin: 16px; max-width: 1100px; }
.rowblock { border: 1px solid #ccc; border-radius: 6px; padding: 10px 14px; margin-bottom: 14px; }
.rowblock h3 { margin: 0 0 4px 0; font-size: 1.05em; }
.num { color: #333; }
.meta { font-size: 0.85em; color: #444; margin: 2px 0 8px 0; }
.field-h { font-size: 0.8em; font-weight: bold; color: #555; text-transform: uppercase; margin-top: 8px; }
.label { max-height: 220px; overflow: auto; white-space: pre-wrap; background: #f7f7f7; border: 1px solid #ddd; padding: 6px; font-size: 0.9em; margin: 2px 0 0 0; }
.question { white-space: pre-wrap; font-size: 1em; margin-top: 2px; }
.completion { white-space: pre-wrap; font-size: 1.15em; line-height: 1.5; margin-top: 2px; padding: 6px; border-left: 3px solid #4a7; }
.scoring { margin-top: 10px; }
.note { width: 60%; }
#count { font-weight: bold; }
#out { width: 100%; font-family: monospace; }
.hidden-ta { position: absolute; left: -9999px; }
"""

SCRIPT = """
function scoredCount(){
  var n=0;
  document.querySelectorAll('section.rowblock').forEach(function(sec){
    var s=sec.querySelector('select');var t=sec.querySelector('input.note');
    if((s&&s.value)||(t&&t.value.trim())){n++;}
  });
  return n;
}
function updateCount(){
  document.getElementById('count').textContent=String(scoredCount());
}
function buildScores(){
  var lines=[];
  document.querySelectorAll('section.rowblock').forEach(function(sec){
    var s=sec.querySelector('select');var t=sec.querySelector('input.note');
    var sv=s?s.value:'';var nv=t?t.value.trim():'';
    if(sv||nv){
      lines.push((sec.getAttribute('data-num')+' '+sec.getAttribute('data-id')+' '+sv+' '+nv).replace(/\\s+$/,''));
    }
  });
  return lines.join('\\n');
}
function flashCopied(btn){
  var old=btn.textContent;btn.textContent='Copied';
  setTimeout(function(){btn.textContent=old;},1500);
}
function copyScores(){
  var btn=document.getElementById('copybtn');
  var text=buildScores();
  var ta=document.getElementById('out');ta.value=text;
  function fallback(){
    ta.select();
    try{document.execCommand('copy');}catch(err){}
    flashCopied(btn);
  }
  if(navigator.clipboard&&navigator.clipboard.writeText){
    navigator.clipboard.writeText(text).then(function(){flashCopied(btn);},fallback);
  }else{
    fallback();
  }
}
document.addEventListener('change',updateCount);
document.addEventListener('input',updateCount);
"""

parts = [
    "<!DOCTYPE html>",
    "<html lang='en'><head>",
    "<meta charset='utf-8'>",
    "<title>Phase 4 final read</title>",
    f"<style>{CSS}</style>",
    "</head><body>",
    "<h1>Phase 4 final read (60 rows)</h1>",
    "<p>Score each row: <b>OK</b>, <b>Minor issue</b>, or <b>Wrong / drop</b>. "
    "Add a note if something is off. The completion should restate the official label only.</p>",
    "<p><button type='button' id='copybtn' onclick='copyScores()'>Copy my scores</button> "
    "Scored: <span id='count'>0</span> of 60</p>",
]
parts.extend(blocks)
parts.append(
    "<h2>My scores (copied text)</h2>"
    "<p><button type='button' onclick='copyScores()'>Copy my scores</button></p>"
    "<textarea id='out' rows='12' readonly></textarea>"
)
parts.append(f"<script>{SCRIPT}</script>")
parts.append("</body></html>")

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(parts) + "\n")

print(f"Wrote {OUT} ({OUT.stat().st_size} bytes)")
print("Rows per language/kind:")
for lang in LANGS:
    for kind in ["explain", "refusal", "answer"]:
        n = sum(1 for r in picked if r["lang"] == lang and r["kind"] == kind)
        print(f"  {lang} {kind}: {n}")
print(f"Total rows: {len(picked)}")
