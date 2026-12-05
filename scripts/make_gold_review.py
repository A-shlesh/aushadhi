#!/usr/bin/env python3
"""Build a review sheet (HTML + CSV) for checking gold explanations in en/kn/hi."""
import argparse
import csv
import json
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("en", "kn", "hi")
COLS = ["id", "lang", "completion", "ok", "note"]


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def group(rows, key):
    out = {}
    for r in rows:  # dicts keep file order
        out.setdefault(r[key], []).append(r)
    return out


def load_existing(path):
    old = {}
    if Path(path).exists():
        with open(path, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                old[r.get("id", "")] = {"ok": r.get("ok", ""), "note": r.get("note", "")}
    return old


def cell(row, question=None):
    rid = escape(row["id"], quote=True)
    q = f'<div class="q">{escape(question)}</div>' if question else ""
    return (f'<div class="col" data-id="{rid}"><div class="lang">{escape(row["lang"].upper())}</div>{q}'
            f'<div class="txt">{escape(row["completion"])}</div>'
            f'<label class="okl"><input type="checkbox" class="ok"> OK</label>'
            f'<input type="text" class="note" placeholder="fix note"></div>')


def cols(rows, with_q=False):
    by = {r["lang"]: r for r in rows}
    return '<div class="cols">' + "".join(
        cell(by[l], by[l].get("question") if with_q else None) if l in by
        else f'<div class="col"><div class="lang">{l.upper()}</div><em>missing</em></div>'
        for l in LANGS) + "</div>"


CSS = """body{font-family:"Noto Sans Kannada","Noto Sans Devanagari","Nirmala UI",sans-serif;margin:0;background:#f4f4f6;color:#222}
#bar{position:sticky;top:0;background:#1f2937;color:#fff;padding:8px 14px;display:flex;gap:10px;align-items:center;flex-wrap:wrap;z-index:5}
#bar button{padding:5px 10px;border:0;border-radius:4px;cursor:pointer}#bar button.on{background:#fbbf24}
main{padding:10px 14px;max-width:1500px;margin:auto}h2{margin:18px 0 6px}
.card{background:#fff;border:1px solid #d5d5db;border-radius:6px;padding:10px;margin:10px 0}
.hd{font-weight:bold;margin-bottom:6px}.hd span{font-weight:normal;color:#555;margin-left:8px}
.badge{background:#2563eb;color:#fff;border-radius:3px;padding:1px 6px;font-size:.8em}.badge.answer{background:#059669}
.label{white-space:pre-wrap;background:#ececef;padding:8px;border-radius:4px;font-size:.9em;margin:6px 0}
.cols{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}@media(max-width:900px){.cols{grid-template-columns:1fr}}
.col{border:1px solid #e1e1e6;border-radius:4px;padding:6px}.col.done{background:#ecfdf5}.lang{font-weight:bold;color:#2563eb}
.q{font-weight:bold;margin:4px 0;white-space:pre-wrap}.txt{white-space:pre-wrap;margin:4px 0}
.note{width:100%;box-sizing:border-box;margin-top:4px;padding:4px}.okl{cursor:pointer}.hide{display:none}"""

JS = r"""
const DATA=JSON.parse(document.getElementById('data').textContent);
const KEY='gold_review:';const cols={};
document.querySelectorAll('.col[data-id]').forEach(c=>cols[c.dataset.id]=c);
let filter='all';
function saved(id){try{return JSON.parse(localStorage.getItem(KEY+id)||'null')}catch(e){return null}}
function state(r){const s=saved(r.id);return s?s:{ok:r.ok,note:r.note}}
function refresh(){let ok=0,notes=0;
 DATA.rows.forEach(r=>{const s=state(r);if(s.ok)ok++;if(s.note)notes++;});
 document.getElementById('counts').textContent=DATA.rows.length+' rows, '+ok+' OK, '+notes+' with notes';
 document.querySelectorAll('.card').forEach(card=>{let show=false;
  card.querySelectorAll('.col[data-id]').forEach(c=>{const s=saved(c.dataset.id)||DATA.byId[c.dataset.id];
   c.classList.toggle('done',!!s.ok);
   if(filter==='all'||(filter==='todo'&&!s.ok)||(filter==='note'&&s.note))show=true;});
  card.classList.toggle('hide',!show);});}
function save(id,c){const s={ok:c.querySelector('.ok').checked?'yes':'',note:c.querySelector('.note').value};
 localStorage.setItem(KEY+id,JSON.stringify(s));refresh();}
DATA.byId={};DATA.rows.forEach(r=>DATA.byId[r.id]=r);
for(const id in cols){const c=cols[id],s=state(DATA.byId[id]);
 c.querySelector('.ok').checked=!!s.ok;c.querySelector('.note').value=s.note||'';
 c.querySelector('.ok').addEventListener('change',()=>save(id,c));
 c.querySelector('.note').addEventListener('input',()=>save(id,c));}
document.querySelectorAll('#bar [data-f]').forEach(b=>b.addEventListener('click',()=>{
 filter=b.dataset.f;document.querySelectorAll('#bar [data-f]').forEach(x=>x.classList.toggle('on',x===b));refresh();}));
function q(v){v=String(v==null?'':v);return /[",\r\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v;}
document.getElementById('exp').addEventListener('click',()=>{
 const lines=[['id','lang','completion','ok','note'].join(',')];
 DATA.rows.forEach(r=>{const s=state(r);lines.push([r.id,r.lang,r.completion,s.ok?'yes':'',s.note].map(q).join(','));});
 const blob=new Blob(['﻿'+lines.join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'});
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='gold_review_filled.csv';
 document.body.appendChild(a);a.click();a.remove();});
refresh();
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sections", default=str(ROOT / "data/seed_sections.jsonl"))
    ap.add_argument("--gold", default=str(ROOT / "data/gold/gold_explanations.jsonl"))
    ap.add_argument("--refusals", default=str(ROOT / "data/gold/refusals.jsonl"))
    ap.add_argument("--out-html", default=str(ROOT / "notes/review/gold_review.html"))
    ap.add_argument("--out-csv", default=str(ROOT / "notes/review/gold_review.csv"))
    a = ap.parse_args()

    sections = {s["id"]: s for s in read_jsonl(a.sections)}
    gold, refs = read_jsonl(a.gold), read_jsonl(a.refusals)
    old = load_existing(a.out_csv)

    rows = []
    for r in gold + refs:
        o = old.get(r["id"], {})
        rows.append({"id": r["id"], "lang": r["lang"], "completion": r["completion"],
                     "ok": o.get("ok", ""), "note": o.get("note", "")})

    parts = []
    gcards = group(gold, "chunk_id")
    for cid, rs in gcards.items():
        s = sections.get(cid, {})
        parts.append(
            f'<div class="card"><div class="hd">{escape(str(s.get("name_in", "?")))}'
            f'<span>{escape(str(s.get("section_title", "")))} | {escape(str(s.get("rx_otc", "")))}'
            f' | {escape(cid)}</span></div><div class="label">{escape(str(s.get("text", "(label text not found)")))}</div>'
            f'{cols(rs)}</div>')
    gold_html = "".join(parts)
    parts = []
    rcards = group(refs, "prompt_id")
    for pid, rs in rcards.items():
        cid = rs[0].get("chunk_id", "")
        kind = str(rs[0].get("kind", ""))
        s = sections.get(cid, {})
        parts.append(
            f'<div class="card"><div class="hd">{escape(pid)} <span class="badge {escape(kind, quote=True)}">{escape(kind)}</span>'
            f'<span>{escape(cid)}</span></div><details><summary>Label text</summary>'
            f'<div class="label">{escape(str(s.get("text", "(label text not found)")))}</div></details>'
            f'{cols(rs, True)}</div>')
    ref_html = "".join(parts)

    blob = json.dumps({"rows": rows}, ensure_ascii=False).replace("</", "<\\/")
    html = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Aushadhi gold review</title><style>{CSS}</style></head><body>'
            f'<div id="bar"><b>Gold review</b><span id="counts"></span>'
            f'<button data-f="all" class="on">all</button><button data-f="todo">not yet marked</button>'
            f'<button data-f="note">has note</button><button id="exp">Export CSV</button></div>'
            f'<main><h2>Gold explanations</h2>{gold_html}<h2>Refusal and answer rows</h2>{ref_html}</main>'
            f'<script type="application/json" id="data">{blob}</script><script>{JS}</script></body></html>')

    for p in (a.out_html, a.out_csv):
        Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out_html).write_text(html, encoding="utf-8")
    with open(a.out_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows, {len(gcards)} gold cards + {len(rcards)} refusal cards -> {a.out_html}, {a.out_csv}")


if __name__ == "__main__":
    sys.exit(main())
