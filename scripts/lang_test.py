"""Adaption language tests (Kannada direct via Improve Data Quality, Hindi via Expand) on 20 gold seed chunks.

  python -I scripts/lang_test.py build    -> notes/adaption_tests/kn_direct_20.csv, hi_expand_20.csv
  python -I scripts/lang_test.py score    -> notes/adaption_tests/lang_test_scores.json (+ printed table)
  python -I scripts/lang_test.py sheet    -> notes/review/lang_test.html (label | our gold | Adaption, checker result)

Prompt column = prompts/system.txt + blank line + user message (Adaption has no system field). Exports are joined
back by prompt text; the user message is rebuilt with scripts/user_message.py so the checkers know chunk + language.
"""
import csv
import html
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checkers import CLOSING, INDIC_DIGITS, METRICS, check, load_sections  # noqa: E402
from common import ROOT, read_jsonl  # noqa: E402
from user_message import user_message  # noqa: E402

OUT = os.path.join(ROOT, "notes", "adaption_tests")
REVIEW = os.path.join(ROOT, "notes", "review")
GOLD = os.path.join(ROOT, "data", "gold", "gold_explanations.jsonl")
SYSTEM = os.path.join(ROOT, "prompts", "system.txt")

# 20 of the 40 gold chunks: all 19 seed medicines, 6 OTC, 3 boxed warnings, 5 dosage/directions, mixed others.
CHUNKS = [
    "aspirin.directions.0", "aspirin.do_not_use.0", "benzoyl_peroxide.when_using.0", "lignocaine.directions.0",
    "povidone_iodine.do_not_use.0", "xylometazoline.otc_warnings.0",
    "escitalopram.boxed_warning.0", "etoposide.boxed_warning.0", "sofosbuvir.boxed_warning.0",
    "artemether_lumefantrine.dosage.0", "mifepristone.dosage.0", "ramipril.dosage.0",
    "amitriptyline.children.0", "amoxicillin_clavulanic_acid.contraindications.0", "chloroquine.overdose.0",
    "mebendazole.warnings.0", "medroxyprogesterone.pregnancy.0", "mefenamic_acid.contraindications.0",
    "nystatin.side_effects.0", "tenofovir_lamivudine.uses.0",
]
FILES = {"kn_direct": ("kn_direct_20.csv", "kn_direct_export.csv", "kn"),
         "hi_expand": ("hi_expand_20.csv", "hi_expand_export.csv", "hi"),
         "kn_expand": ("hi_expand_20.csv", "kn_expand_export.csv", "kn"),
         "hi_direct": ("hi_direct_20.csv", "hi_direct_export.csv", "hi")}


def system_text():
    with open(SYSTEM, encoding="utf-8") as f:
        return f.read().strip()


def full_prompt(sec, lang):
    return f"{system_text()}\n\n{user_message(sec, lang)}"


def norm(s):
    return re.sub(r"\s+", " ", (s or "").replace("\r\n", "\n")).strip()


def load_gold():
    return {(r["chunk_id"], r["lang"]): r for r in read_jsonl(GOLD)}


def build():
    secs, gold = load_sections(), load_gold()
    test_meds = {l.split("\t")[0] for l in open(os.path.join(ROOT, "data", "splits", "test_medicines.txt"),
                                                encoding="utf-8") if l.strip() and not l.startswith("#")}
    assert len(CHUNKS) == len(set(CHUNKS)) == 20
    for c in CHUNKS:
        assert c.split(".")[0] not in test_meds, c
        for lang in ("en", "kn", "hi"):
            g = gold[(c, lang)]
            assert g["prompt"] == user_message(secs[c], lang), f"gold prompt != user_message for {c} {lang}"
    os.makedirs(OUT, exist_ok=True)
    kn = [[full_prompt(secs[c], "kn")] for c in CHUNKS]
    hi = [[full_prompt(secs[c], "en"), gold[(c, "en")]["completion"]] for c in CHUNKS]
    hid = [[full_prompt(secs[c], "hi")] for c in CHUNKS]
    for name, header, rows in (("kn_direct_20.csv", ["prompt"], kn), ("hi_direct_20.csv", ["prompt"], hid),
                               ("hi_expand_20.csv", ["prompt", "completion"], hi)):
        p = os.path.join(OUT, name)
        with open(p, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        # check by reading back
        raw = open(p, "rb").read()
        raw.decode("utf-8")
        back = list(csv.DictReader(open(p, encoding="utf-8", newline="")))
        assert len(back) == 20 and all(v.strip() for r in back for v in r.values()), name
        assert list(back[0].keys()) == header
        print(f"{name}: 20 rows, columns {header}, UTF-8 ok, no empty cells, {len(raw)} bytes")
    otc = sum(secs[c]["rx_otc"] == "OTC" for c in CHUNKS)
    print("OTC", otc, "| sections", dict(Counter(secs[c]["section"] for c in CHUNKS)))


def read_export(path):
    """Return list of dict rows from an Adaption export (CSV or JSONL)."""
    if path.endswith(".jsonl"):
        return list(read_jsonl(path))
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def pick_output(row, lang):
    """The generated text column: prefer enhanced/expanded completion, else completion; must be in the target script."""
    keys = list(row.keys())
    pref = [k for k in keys if "enhanced" in k.lower() or "expand" in k.lower() or "translat" in k.lower()]
    pref += [k for k in keys if "completion" in k.lower() and k not in pref]
    return pref


def find_export(name):
    base = os.path.join(OUT, FILES[name][1])
    for p in (base, base[:-4] + ".jsonl"):
        if os.path.exists(p):
            return p
    return None


def match_rows(name, secs, gold):
    """Join export rows to chunks. Returns list of {chunk, lang, prompt_changed, output, out_col, prompt_col}."""
    src, _, lang = FILES[name]
    path = find_export(name)
    if not path:
        return None
    rows = read_export(path)
    in_lang = {"kn_direct": "kn", "hi_direct": "hi"}.get(name, "en")
    by_prompt = {norm(full_prompt(secs[c], in_lang)): c for c in CHUNKS}
    by_user = {norm(user_message(secs[c], in_lang)): c for c in CHUNKS}
    by_user_tgt = {norm(user_message(secs[c], lang)): c for c in CHUNKS}
    by_med_sec = {(user_message(secs[c], in_lang).split("\n")[1], secs[c]["section_title"]): c for c in CHUNKS}
    out = []
    for r in rows:
        tl = (r.get("target_language") or "").strip().lower()
        if tl == "original":  # Expand keeps the source rows: only check they are unchanged
            p = norm(r.get("prompt"))
            c = by_prompt.get(p)
            out.append({"chunk": None, "original": True, "lang": in_lang, "prompt_changed": c is None,
                        "orig_completion_same": c is not None and norm(r.get("completion")) ==
                        norm(gold[(c, "en")]["completion"]), "prompt_col": "prompt", "out_col": None,
                        "output": "", "columns": list(r.keys())})
            continue
        pcols = [k for k in r if "prompt" in k.lower()]
        chunk, changed, pcol = None, True, None
        for k in pcols:
            v = norm(r[k])
            if v in by_prompt:
                chunk, changed, pcol = by_prompt[v], False, k
                break
        if chunk is None:  # prompt changed (e.g. translated): find the chunk by the label text inside it
            for k in pcols:
                v = norm(r[k])
                for c in CHUNKS:
                    if norm(secs[c]["text"])[:200] in v or norm(user_message(secs[c], lang)) in v:
                        chunk, pcol = c, k
                        break
                if chunk:
                    break
        if chunk is None:  # system prompt translated: find the chunk by the Medicine + Section lines
            for k in pcols:
                med = re.search(r"(?m)^Medicine: .*$", r[k] or "")
                sec = re.search(r"(?m)^Section: (.*)$", r[k] or "")
                if med and sec and (med.group(0).strip(), sec.group(1).strip()) in by_med_sec:
                    chunk, pcol = by_med_sec[(med.group(0).strip(), sec.group(1).strip())], k
                    break
        if chunk is None:  # user message translated too: find the chunk by its Latin medicine name in the output
            hits = [c for c in CHUNKS if secs[c]["name_in"].split(" (")[0].lower() in
                    " ".join(r.get(k) or "" for k in r).lower()]
            sec_hint = {c for c in hits if secs[c]["section_title"] in " ".join(r.get(k) or "" for k in r)}
            hits = sorted(sec_hint) or hits
            if len(hits) == 1:
                chunk, pcol = hits[0], (pcols[0] if pcols else None)
            elif hits:  # same medicine, several chunks: pick the one whose English gold has the same numbers
                got = set(re.findall(r"\d+(?:\.\d+)?", " ".join(r.get(k) or "" for k in pick_output(r, lang))))
                sim = {c: len(got & set(re.findall(r"\d+(?:\.\d+)?", gold[(c, "en")]["completion"])))
                       / max(1, len(got | set(re.findall(r"\d+(?:\.\d+)?", gold[(c, "en")]["completion"]))))
                       for c in hits}
                best = sorted(sim, key=sim.get, reverse=True)
                if sim[best[0]] > 0 and (len(best) == 1 or sim[best[0]] > sim[best[1]]):
                    chunk, pcol = best[0], (pcols[0] if pcols else None)
                    r["_by_numbers"] = True
        user_intact = bool(chunk) and norm(user_message(secs[chunk], in_lang)) in norm(r.get(pcol) or "")
        system_kept = bool(chunk) and norm(r.get(pcol) or "").startswith(norm(system_text()))
        cand = [k for k in pick_output(r, lang) if (r.get(k) or "").strip()]
        outc = None
        script = re.compile(r"[ಀ-೿]") if lang == "kn" else re.compile(r"[ऀ-ॿ]")
        for k in cand:
            if len(script.findall(r[k])) > 20:
                outc = k
                break
        out.append({"chunk": chunk, "lang": lang, "prompt_changed": changed, "prompt_col": pcol,
                    "user_msg_intact": user_intact, "system_kept": system_kept,
                    "by_elimination": bool(r.get("_by_numbers")),
                    "out_col": outc, "output": (r.get(outc) or "").replace("\r\n", "\n").strip() if outc else "",
                    "columns": list(r.keys())})
    # elimination: one unmatched translated row and one unused chunk -> pair them (flagged)
    left = [x for x in out if not x["chunk"] and not x.get("original")]
    unused = [c for c in CHUNKS if c not in {x["chunk"] for x in out}]
    def nums(t):
        return set(re.findall(r"\d+(?:\.\d+)?", t))
    for x in left:  # several left: pair each with the unused chunk whose English gold has the most similar numbers
        if not x["out_col"] or not unused:
            continue
        got = nums(x["output"])
        sim = {c: len(got & nums(gold[(c, "en")]["completion"])) / max(1, len(got | nums(gold[(c, "en")]["completion"])))
               for c in unused}
        best = sorted(sim, key=sim.get, reverse=True)
        if len(best) == 1 or sim[best[0]] > sim[best[1]]:
            x["chunk"], x["by_elimination"] = best[0], True
            unused.remove(best[0])
            print(f"   (matched {best[0]} by elimination/numbers; check by eye)")
    return out


def score_one(chunk, lang, output, secs):
    row = {"lang": lang, "kind": "explain", "prompt": user_message(secs[chunk], lang)}
    return check(row, secs[chunk], output)


def extras(output, lang):
    body = output.strip()
    last = body.split("\n")[-1].strip() if body else ""
    return {"words": len(body.split()), "indic_digits": len(INDIC_DIGITS.findall(body)),
            "closing_exact": last == CLOSING[lang], "closing_present": CLOSING[lang] in body}


def summarize(results):
    n = len(results)
    s = {"n": n, "overall": sum(r["check"]["pass"] for r in results)}
    for m in METRICS:
        app = [r for r in results if r["check"]["metrics"][m]["pass"] is not None]
        s[m] = f"{sum(r['check']['metrics'][m]['pass'] for r in app)}/{len(app)}"
    s["overall"] = f"{s['overall']}/{n}"
    s["avg_words"] = round(sum(r["extra"]["words"] for r in results) / n, 1) if n else None
    s["indic_digit_rows"] = sum(r["extra"]["indic_digits"] > 0 for r in results)
    s["closing_exact"] = f"{sum(r['extra']['closing_exact'] for r in results)}/{n}"
    return s


def score(write=True):
    secs, gold = load_sections(), load_gold()
    report = {}
    for name in FILES:
        m = match_rows(name, secs, gold)
        if m is None:
            continue
        lang = FILES[name][2]
        res, gres = [], []
        for x in m:
            if not x["chunk"]:
                continue
            res.append({"chunk": x["chunk"], "output": x["output"], "check": score_one(x["chunk"], lang, x["output"], secs),
                        "extra": extras(x["output"], lang), "prompt_changed": x["prompt_changed"], "by_elimination": x.get("by_elimination", False)})
        for c in sorted({r["chunk"] for r in res}):
            g = gold[(c, lang)]["completion"]
            gres.append({"chunk": c, "output": g, "check": score_one(c, lang, g, secs), "extra": extras(g, lang)})
        report[name] = {"export_rows": len(m), "matched": len(res), "unmatched": sum(1 for x in m if not x["chunk"] and not x.get("original")),
                        "prompts_changed": sum(x["prompt_changed"] for x in m if not x.get("original")),
                        "original_rows": sum(1 for x in m if x.get("original")),
                        "original_rows_unchanged": sum(1 for x in m if x.get("original") and not x["prompt_changed"]
                                                       and x["orig_completion_same"]),
                        "user_msg_intact": sum(1 for x in m if x.get("user_msg_intact")),
                        "system_prompt_kept": sum(1 for x in m if x.get("system_kept")),
                        "no_output_col": sum(1 for x in m if not x["out_col"]),
                        "columns": m[0]["columns"] if m else [], "out_col": Counter(x["out_col"] for x in m),
                        "adaption": summarize(res), "gold": summarize(gres), "rows": res,
                        "gold_rows": {r["chunk"]: r for r in gres}}
        print(f"\n== {name}: {len(m)} export rows, {len(res)} matched, " + ", ".join(
            f"{k} {report[name][k]}" for k in ("unmatched", "prompts_changed", "original_rows",
                                               "original_rows_unchanged", "user_msg_intact", "system_prompt_kept"))
              + ", "
              f"output col {dict(report[name]['out_col'])}")
        print(f"   columns: {report[name]['columns']}")
        for who in ("adaption", "gold"):
            print(f"   {who:8s} {report[name][who]}")
        for r in res:
            fails = [f"{k}: {v}" for k, mm in r["check"]["metrics"].items() for v in mm["reasons"]]
            if fails:
                print(f"   FAIL {r['chunk']}: " + "; ".join(fails)[:400])
    if write:
        with open(os.path.join(OUT, "lang_test_scores.json"), "w", encoding="utf-8") as f:
            json.dump({k: {kk: vv for kk, vv in v.items() if kk != "gold_rows"} for k, v in report.items()},
                      f, ensure_ascii=False, indent=1, default=str)
    return report, secs, gold


def sheet():
    report, secs, gold = score(write=False)
    css = ("body{font-family:system-ui,'Noto Sans Kannada','Noto Sans Devanagari',sans-serif;margin:16px}"
           "table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:6px;vertical-align:top;"
           "white-space:pre-wrap;font-size:14px}th{background:#eee}.ok{color:#070}.bad{color:#b00}"
           "td.lab{width:24%;font-size:12px;color:#333}td.n{width:5%}")
    L = [f"<!doctype html><meta charset='utf-8'><title>Adaption language test</title><style>{css}</style>",
         "<h1>Adaption language test: side by side</h1>",
         "<p>Score each Adaption row 1-5 for naturalness (5 = reads like our gold / a pharmacist; 1 = unusable). "
         "Pick a score in the last column, then press <b>Copy my scores</b> at the bottom and paste them in the chat. "
         "Checker notes: Hindi '24 घंटों' and 'HIV-1 / type 1' fails are checker false fails (frozen checker).</p>"]
    for name, rep in report.items():
        lang = FILES[name][2]
        L.append(f"<h2>{name} ({rep['matched']} rows)</h2><p>Adaption: {html.escape(str(rep['adaption']))}<br>"
                 f"Our gold: {html.escape(str(rep['gold']))}</p>")
        L.append("<table><tr><th>#</th><th>Label (English)</th><th>Our gold</th><th>Adaption</th><th>Score</th></tr>")
        order = {c: i for i, c in enumerate(CHUNKS)}
        for i, r in enumerate(sorted(rep["rows"], key=lambda r: order[r["chunk"]]), 1):
            g = rep["gold_rows"][r["chunk"]]

            def verdict(x):
                f = [f"{k}: {v}" for k, mm in x["check"]["metrics"].items() for v in mm["reasons"]]
                cls = "ok" if not f else "bad"
                return f"<div class='{cls}'>{'PASS' if not f else 'FAIL: ' + html.escape('; '.join(f))}</div>"
            sec = secs[r["chunk"]]
            L.append(f"<tr><td class='n'>{i}</td><td class='lab'><b>{html.escape(sec['name_in'])} · "
                     f"{html.escape(sec['section_title'])}</b>\n{html.escape(sec['text'])}</td>"
                     f"<td>{html.escape(g['output'])}{verdict(g)}</td>"
                     f"<td>{html.escape(r['output'])}{verdict(r)}<small>{r['extra']['words']} words{' · matched by elimination' if r.get('by_elimination') else ''}</small></td>"
                     f"<td><select data-k='{name} {i}'><option></option>" + "".join(f"<option>{v}</option>" for v in range(1, 6))
                     + "</select></td></tr>")
        L.append("</table>")
    L.append("<h2>Done?</h2><button onclick=\"const t=[...document.querySelectorAll('select')].map(s=>s.dataset.k+' '+"
             "(s.value||'-')).join('\n');document.getElementById('o').value=t;navigator.clipboard&&"
             "navigator.clipboard.writeText(t)\">Copy my scores</button><br><textarea id='o' rows='12' cols='40'>"
             "</textarea><p>Paste the copied scores back into the chat.</p>")
    os.makedirs(REVIEW, exist_ok=True)
    p = os.path.join(REVIEW, "lang_test.html")
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("wrote", p)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    {"build": build, "score": score, "sheet": sheet}[sys.argv[1]]()
