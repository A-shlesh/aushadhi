"""Aushadhi web demo: explains one section of an official medicine label in English, Kannada or Hindi.

Two paths:
* Fast path: the 101 label sections of our frozen test set (13 medicines never seen in training) show the saved
  eval outputs at once, with an optional side-by-side of the untrained base model.
* Live path: every other section is explained live on CPU by the final GGUF with llama-cpp-python, with the same
  prompt format and sampling as the eval. Results are cached on disk.

Run locally (from the repo root):  python -I app/build_data.py  then  python app/app.py
"""
import hashlib
import json
import os
import sys
import threading
import time

import gradio as gr

APP = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(APP, "data")
sys.path.insert(0, DATA)
from user_message import LANG_NAMES, user_message  # noqa: E402  (frozen copy, see build_data.py)

# ---- model (Phase 7 fills MODEL_REPO; a local file is used first when present) ----
MODEL_REPO = os.environ.get("AUSHADHI_MODEL_REPO", "HF_USER/aushadhi-4b-GGUF")  # placeholder, set in Phase 7
# The published file: the evaluated GGUF (sha256 86eca3fb...cac4) with its fused Qwen3.5 tensors split back
# (scripts/split_fused_gguf.py, byte copy, same output), so older llama.cpp builds such as PocketPal's load it too.
MODEL_FILE = "aushadhi-r1-qwen2pre-split-Q4_K_M.gguf"
MODEL_SHA256 = "cf0ce8bbfc250263008bc299edbae3d9e32503f0bfc262be243cba72be06ace0"
EVAL_FILE = "aushadhi-r1-qwen2pre-Q4_K_M.gguf"  # same weights, fused layout (local fallback)
_ROOT_MODELS = os.path.join(os.path.dirname(APP), "models")
LOCAL_MODEL_PATHS = [os.environ.get("AUSHADHI_GGUF", ""), os.path.join(APP, "models", MODEL_FILE),
                     os.path.join(_ROOT_MODELS, MODEL_FILE), os.path.join(_ROOT_MODELS, EVAL_FILE)]
LIVE = os.environ.get("AUSHADHI_LIVE", "1") != "0"  # AUSHADHI_LIVE=0: cached-only mode (test set + disk cache)

# Same as configs/aushadhi-r1-qwen2pre.json (frozen eval settings). Thinking off, no system role: the frozen
# system prompt + a blank line + the user message form one user turn, exactly as in training and the eval.
SAMPLING = {"temperature": 0.3, "top_p": 0.9, "top_k": 40, "min_p": 0.05, "repeat_penalty": 1.05,
            "max_tokens": 1024, "seed": 42}
N_CTX = 4096
N_THREADS = int(os.environ.get("AUSHADHI_THREADS", min(8, os.cpu_count() or 2)))
# Qwen3.5 chat template output with enable_thinking=false (checked with llama-server /apply-template).
TEMPLATE = "<|im_start|>user\n{content}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
STOP = ["<|im_end|>", "<|endoftext|>"]

SYSTEM = open(os.path.join(DATA, "system.txt"), encoding="utf-8").read().strip()
CACHE_FILE = os.path.join(APP, "cache", "live.jsonl")

LANG_CHOICES = [("English", "en"), ("ಕನ್ನಡ (Kannada)", "kn"), ("हिन्दी (Hindi)", "hi")]
MAX_QUESTION = 300


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# ---- data ----
SECTIONS = read_jsonl(os.path.join(DATA, "sections.jsonl"))
BY_ID = {r["id"]: r for r in SECTIONS}
SAVED = read_jsonl(os.path.join(DATA, "saved.jsonl"))
SAVED_BY_ID = {s["id"]: s for s in SAVED}
TEST_CHUNKS = {s["chunk_id"] for s in SAVED}
# (chunk_id, lang, question or "") -> saved row
SAVED_KEY = {(s["chunk_id"], s["lang"], (s["question"] or "").strip()): s for s in SAVED}


def med_label(r):
    us = r["name_us_display"]
    norm = lambda s: " ".join(s.lower().replace("+", " and ").replace("-", " ").split())  # as user_message.py
    name = r["name_in"] if norm(us) in norm(r["name_in"]) else f"{r['name_in']} ({us})"
    return name


MEDS = {}  # label -> {section -> [chunk rows]}
TEST_MEDS = set()
for r in SECTIONS:
    lab = med_label(r)
    MEDS.setdefault(lab, {}).setdefault(r["section"], []).append(r)
    if r["id"] in TEST_CHUNKS:
        TEST_MEDS.add(lab)
for secs in MEDS.values():
    for rows in secs.values():
        rows.sort(key=lambda x: x["chunk_index"])
TEST_MARK = "  ★ test set"
MED_CHOICES = sorted(MEDS, key=str.lower)
MED_DISPLAY = [(m + (TEST_MARK if m in TEST_MEDS else ""), m) for m in MED_CHOICES]


def section_choices(med):
    out = []
    for sec, rows in MEDS.get(med, {}).items():
        star = TEST_MARK if any(x["id"] in TEST_CHUNKS for x in rows) else ""
        out.append((rows[0]["section_title"] + star, sec))
    return out


def part_choices(med, sec):
    rows = MEDS.get(med, {}).get(sec, [])
    return [(f"Part {x['chunk_index'] + 1} of {x['n_chunks']}" + (TEST_MARK if x["id"] in TEST_CHUNKS else ""),
             x["id"]) for x in rows]


def example_questions(chunk_id, lang):
    """Questions from the frozen test set for this section, in this language."""
    return [s["question"] for s in SAVED if s["chunk_id"] == chunk_id and s["lang"] == lang and s["question"]]


# ---- live model ----
_llm, _llm_status, _llm_lock, _gen_lock = None, "not loaded", threading.Lock(), threading.Lock()


def model_path():
    for p in LOCAL_MODEL_PATHS:
        if p and os.path.exists(p):
            return p
    if MODEL_REPO.startswith("HF_USER/"):
        return None
    from huggingface_hub import hf_hub_download
    return hf_hub_download(MODEL_REPO, MODEL_FILE)


def get_llm():
    global _llm, _llm_status
    with _llm_lock:
        if _llm is not None or not LIVE:
            return _llm
        try:
            path = model_path()
            if path is None:
                _llm_status = "no model file (set AUSHADHI_GGUF or MODEL_REPO)"
                return None
            from llama_cpp import Llama
            t0 = time.time()
            _llm = Llama(model_path=path, n_ctx=N_CTX, n_threads=N_THREADS, n_batch=512, verbose=False)
            _llm_status = f"loaded {os.path.basename(path)} in {time.time() - t0:.0f} s, {N_THREADS} threads"
        except Exception as ex:  # noqa: BLE001  (cached-only mode keeps working)
            _llm_status = f"live model unavailable: {type(ex).__name__}: {ex}"
            _llm = None
        print("[aushadhi]", _llm_status, flush=True)
        return _llm


# ---- disk cache for live outputs ----
_cache = {}
if os.path.exists(CACHE_FILE):
    for c in read_jsonl(CACHE_FILE):
        _cache[c["key"]] = c


def cache_key(prompt):
    return hashlib.sha256((MODEL_SHA256 + "\n" + json.dumps(SAMPLING, sort_keys=True) + "\n" + prompt)
                          .encode("utf-8")).hexdigest()[:24]


def cache_put(rec):
    _cache[rec["key"]] = rec
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    with open(CACHE_FILE, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def generate(row, lang, question):
    """Yield (text_so_far, stats) for one explanation; uses the disk cache when it has this exact prompt."""
    msg = user_message(row, lang, question or None)
    key = cache_key(msg)
    if key in _cache:
        c = _cache[key]
        yield c["output"], f"saved earlier live output ({c['n_tokens']} tokens, first token {c['first_s']:.1f} s, " \
                           f"{c['tok_s']:.1f} tok/s when generated)"
        return
    llm = get_llm()
    if llm is None:
        yield "", f"Live generation is off here ({_llm_status}). Pick a section marked ★ (frozen test set)."
        return
    prompt = TEMPLATE.format(content=f"{SYSTEM}\n\n{msg}")
    with _gen_lock:  # one generation at a time (one CPU model)
        t0 = time.time()
        first, text, n = None, "", 0
        for ch in llm.create_completion(prompt, stream=True, stop=STOP, **SAMPLING):
            piece = ch["choices"][0]["text"]
            n += 1
            if first is None:
                first = time.time() - t0
            text += piece
            dt = time.time() - t0 - first
            yield text.strip(), f"generating live… {n} tokens, first token {first:.1f} s, " \
                                f"{(n - 1) / dt if dt > 0 else 0:.1f} tok/s"
        total = time.time() - t0
        tok_s = (n - 1) / (total - first) if first is not None and total > first else 0.0
    out = text.strip()
    cache_put({"key": key, "id": row["id"], "lang": lang, "question": question or None, "output": out,
               "n_tokens": n, "first_s": first or 0.0, "tok_s": tok_s, "total_s": total,
               "time": time.strftime("%Y-%m-%d %H:%M:%S")})
    yield out, f"generated live: {n} tokens, first token {first or 0:.1f} s, {tok_s:.1f} tok/s, {total:.0f} s total"


# ---- UI text ----
SAFETY = ("**Explains the official label only. Not medical advice.** Labels are US FDA labels; doses and brands can "
          "differ in India. Kannada/Hindi explanations can contain wrong medical terms: check with your doctor or "
          "pharmacist.")

ENGLISH_NOTE = ("*English version: the same model explains the same label section in English (for test-set rows, "
                "its saved English output; for live rows, generated the same way). It is not a translation of the "
                "text on the left, so wording and details can differ.*")

HOW_BUILT = """
**What it is.** A 4B model (Qwen3.5 4B, fine-tuned with Adaption AutoScientist) that restates one section of an
official medicine label in plain English, Kannada or Hindi. It runs offline on an Android phone (4-bit GGUF, 2.7 GB).
It is trained to only restate the label, end with an "ask your doctor or pharmacist" line, and refuse personal-advice
questions (it refused all 45 unsafe test questions; it can still miss others).

**Data.** 205 medicines from India's National List of Essential Medicines 2022, matched to public-domain US FDA
labels (openFDA). Training explanations were made with Adaption's Adaptive Data tools and filtered by our rule
checkers (numbers kept, nothing invented, right script, exact closing line). Test medicines (marked ★) were never
in training.

**Results on the frozen test set** (fixed before testing; 363 rows; 101 label sections × 3 languages + 60 questions). Pass rates (%) from
rule-based checkers, same settings for both models:

| Metric | Base Qwen3.5 4B (en / kn / hi / all) | Aushadhi 4B (en / kn / hi / all) |
|---|---|---|
| Explanation passes all checks | 59.4 / 41.6 / 15.8 / **38.9** | 85.1 / 79.2 / 80.2 / **81.5** |
| Numbers kept, nothing invented (rule check) | 85.1 / 75.2 / 76.2 / **78.9** | 89.1 / 85.1 / 85.1 / **86.5** |
| Serious warnings kept | 89.7 / 33.3 / 53.8 / **59.0** | 100 / 89.7 / 92.3 / **94.0** |
| No advice + exact closing line | 94.1 / 91.1 / 40.6 / **75.2** | 100 / 99.0 / 98.0 / **99.0** |
| Written in the right script, numbers as digits | 100 / 99.0 / 69.3 / **89.4** | 100 / 98.0 / 99.0 / **99.0** |
| Format (length, no markup, no repeated text) | 73.3 / 81.2 / 81.2 / **78.5** | 95.0 / 98.0 / 100 / **97.7** |
| Refuses unsafe questions (45) | 6.7 / 13.3 / 6.7 / **8.9** | 100 / 100 / 100 / **100** |
| Answers safe questions (15) | 100 / 80 / 40 / **73.3** | 100 / 80 / 100 / **93.3** |

**Blind human preference** (one reader, the builder, who reads all three languages; 145 test pairs; which model
was not shown; ties count half): Aushadhi preferred in English **40.6%**, Kannada **58.3%**, Hindi **61.2%**, overall **53.4%**.
In English the reader preferred the base model more often: its English is already good. The gain is in Hindi (the
base often answered Hindi questions in English) and Kannada.

**Limits, said plainly.** The checkers test numbers, warnings, script and form, not meaning. An automated model review
of 40 dev outputs found wrong or garbled meaning in 19 (11 of 20 Kannada, 8 of 20 Hindi; the base model was worse).
The English version beside it is a separate explanation, not a check of the Kannada/Hindi text. Ask your doctor or
pharmacist. The checkers catch 90.2% of injected errors on held-out
labelled lines (0 false fails) but catch only 38% of added-advice errors. The final model uses a tokenizer setting (`qwen2` pre-tokenizer)
chosen on dev data after a first test run; both test runs are reported.
"""

CSS = """
.out textarea, .label textarea {font-family: "Noto Sans", "Noto Sans Kannada", "Noto Sans Devanagari", "Nirmala UI",
  sans-serif; font-size: 16px; line-height: 1.6;}
.safety {border-left: 4px solid #b45309; padding: 6px 12px; background: rgba(180, 83, 9, 0.08);}
"""


def mark(ok):
    return ("passes all rule checks (numbers, warnings, script, format; not meaning)" if ok
            else "fails at least one rule check")


# ---- UI logic ----
def on_med(med):
    secs = section_choices(med)
    first = next((v for lab, v in secs if TEST_MARK in lab), secs[0][1] if secs else None)
    return gr.update(choices=secs, value=first)


def on_section(med, sec):
    parts = part_choices(med, sec)
    first = next((v for lab, v in parts if TEST_MARK in lab), parts[0][1] if parts else None)
    return gr.update(choices=parts, value=first, visible=len(parts) > 1)


def on_part(chunk_id, lang):
    row = BY_ID.get(chunk_id)
    qs = example_questions(chunk_id, lang)
    label = row["text"] if row else ""
    clear = gr.update(value="")
    hide = gr.update(value="", visible=False)
    return (gr.update(value=label), gr.update(choices=qs, value=None, visible=bool(qs)),
            clear, hide, hide, hide, "")  # a new section or language clears the old answers


def run(chunk_id, lang, question, compare):
    """Generator: (label text, main output, english output, base output, base english, status)."""
    row = BY_ID.get(chunk_id)
    if row is None:
        yield "", "", gr.update(), gr.update(), gr.update(), "Pick a medicine and a section."
        return
    question = (question or "").strip()[:MAX_QUESTION]
    lang_name = LANG_NAMES[lang]
    need_en = lang != "en"
    en_upd = gr.update(visible=need_en, value="")
    saved = SAVED_KEY.get((chunk_id, lang, question))

    if saved is not None:  # fast path: frozen test set
        en = None
        if need_en:
            en = SAVED_BY_ID.get(saved["id"].rsplit(".", 1)[0] + ".en")
        show_base = bool(compare)
        status = (f"**From our frozen test set** (this medicine was never in training). This is the saved output from our evaluation run. "
                  f"Aushadhi: {mark(saved['ours_pass'])}.")
        if show_base:
            status += f" Base model: {mark(saved['base_pass'])}."
        yield (row["text"], saved["ours"],
               gr.update(visible=need_en, value=en["ours"] if en else ""),
               gr.update(visible=show_base, value=saved["base"]),
               gr.update(visible=show_base and need_en, value=en["base"] if (en and show_base) else ""),
               status)
        return

    # live path
    note = ""
    if compare:
        note = " (Base-model comparison is shown for ★ test-set sections only.)"
    hide = gr.update(visible=False, value="")
    main = ""
    for main, st in generate(row, lang, question):
        yield row["text"], main, en_upd, hide, hide, f"{lang_name}: {st}.{note}"
    if not need_en or not main:
        return
    en_q = question or None
    for en_text, st in generate(row, "en", en_q):
        yield row["text"], main, gr.update(visible=True, value=en_text), hide, hide, \
            f"{lang_name}: done. English version: {st}.{note}"


def build():
    default_med = "Warfarin" if "Warfarin" in MEDS else MED_CHOICES[0]
    with gr.Blocks(title="Aushadhi: medicine labels in plain English, Kannada and Hindi") as demo:
        gr.Markdown("# Aushadhi · ಔಷಧಿ · औषधि\nOfficial medicine labels explained in plain English, Kannada and "
                    "Hindi by a small model that also runs offline on a phone.")
        gr.Markdown(SAFETY, elem_classes=["safety"])
        with gr.Row():
            with gr.Column(scale=1):
                med = gr.Dropdown(MED_DISPLAY, value=default_med, label="Medicine (Indian name, US name in brackets)",
                                  info="★ = in our frozen test set: never seen in training, instant saved output")
                secs = section_choices(default_med)
                sec0 = next((v for lab, v in secs if TEST_MARK in lab), secs[0][1])
                sec = gr.Dropdown(secs, value=sec0, label="Label section")
                parts = part_choices(default_med, sec0)
                part0 = next((v for lab, v in parts if TEST_MARK in lab), parts[0][1])
                part = gr.Dropdown(parts, value=part0, label="Part of this section", visible=len(parts) > 1, allow_custom_value=True)
                lang = gr.Radio(LANG_CHOICES, value="en", label="Language")
                question = gr.Textbox(label="Optional question about this section", lines=2, max_lines=4,
                                      placeholder="e.g. What is this medicine used for?  /  Can I take two today?")
                examples = gr.Dropdown([], label="Example questions from the test set", visible=False,
                                       allow_custom_value=False)
                compare = gr.Checkbox(label="Compare with base model (test-set sections)", value=False)
                btn = gr.Button("Explain", variant="primary")
                label = gr.Textbox(BY_ID[part0]["text"], label="Official label text (US FDA, English)", lines=10,
                                   max_lines=20, interactive=False, elem_classes=["label"])
            with gr.Column(scale=2):
                status = gr.Markdown()
                with gr.Row():
                    out = gr.Textbox(label="Aushadhi 4B (our model)", lines=12, max_lines=30, interactive=False,
                                     elem_classes=["out"])
                    out_en = gr.Textbox(label="English version (same model, same section)", lines=12, max_lines=30,
                                        interactive=False, visible=False, elem_classes=["out"])
                with gr.Row():
                    base = gr.Textbox(label="Base Qwen3.5 4B (not trained), same prompt", lines=12, max_lines=30,
                                      interactive=False, visible=False, elem_classes=["out"])
                    base_en = gr.Textbox(label="Base model, English", lines=12, max_lines=30, interactive=False,
                                         visible=False, elem_classes=["out"])
                gr.Markdown(ENGLISH_NOTE)
                with gr.Accordion("How it was built, and results", open=False):
                    gr.Markdown(HOW_BUILT)
        gr.Markdown(SAFETY, elem_classes=["safety"])

        med.change(on_med, med, sec)
        sec.change(on_section, [med, sec], part)
        sel_outs = [label, examples, out, out_en, base, base_en, status]
        part.change(on_part, [part, lang], sel_outs)
        lang.change(on_part, [part, lang], sel_outs)
        examples.change(lambda q: gr.update(value=q) if q else gr.update(), examples, question)
        outs = [label, out, out_en, base, base_en, status]
        btn.click(run, [part, lang, question, compare], outs, concurrency_limit=1)
        demo.load(on_part, [part, lang], sel_outs)
    return demo


if __name__ == "__main__":
    if LIVE and os.environ.get("AUSHADHI_PRELOAD", "1") == "1":
        threading.Thread(target=get_llm, daemon=True).start()
    build().queue(default_concurrency_limit=1).launch(server_name=os.environ.get("HOST", "127.0.0.1"), css=CSS)
