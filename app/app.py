"""Aushadhi web demo: explains one section of an official medicine label in English, Kannada or Hindi.

A prepared example for the exact public Paracetamol Uses passage is labeled separately.
Two model paths:
* Fast path: the 101 label sections of our frozen test set (13 medicines never seen in training) show the saved
  eval outputs at once, with an optional side-by-side of the untrained base model.
* Live path: every other section is explained live on CPU by the final GGUF with llama-cpp-python, with the same
  prompt format and sampling as the eval. Only question-free outputs are cached. Set AUSHADHI_LIVE=1 to enable.

Run locally (from the repo root):  python -I app/build_data.py  then  python app/app.py
"""
import hashlib
import json
import os
import re
import sys
import threading
import time

import gradio as gr

APP = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(APP, "data")
with open(os.path.join(APP, "ui.json"), encoding="utf-8") as f:
    UI = json.load(f)
with open(os.path.join(APP, "prepared.json"), encoding="utf-8") as f:
    PREPARED = json.load(f)


def ui(lang, key):
    return UI["strings"][key][{"en": 0, "kn": 1, "hi": 2}[lang]]


sys.path.insert(0, DATA)
from user_message import LANG_NAMES, user_message  # noqa: E402  (frozen copy, see build_data.py)

# ---- model (a local file is used first when present) ----
MODEL_REPO = os.environ.get("AUSHADHI_MODEL_REPO", "ashlesh-shetty/aushadhi-4b")
# The published file: the evaluated GGUF (sha256 86eca3fb...cac4) with its fused Qwen3.5 tensors split back
# (scripts/split_fused_gguf.py, byte copy, same output), so older llama.cpp builds such as PocketPal's load it too.
MODEL_FILE = "aushadhi-r1-qwen2pre-split-Q4_K_M.gguf"
MODEL_SHA256 = "cf0ce8bbfc250263008bc299edbae3d9e32503f0bfc262be243cba72be06ace0"
EVAL_FILE = "aushadhi-r1-qwen2pre-Q4_K_M.gguf"  # same weights, fused layout (local fallback)
_ROOT_MODELS = os.path.join(os.path.dirname(APP), "models")
LOCAL_MODEL_PATHS = [os.environ.get("AUSHADHI_GGUF", ""), os.path.join(APP, "models", MODEL_FILE),
                     os.path.join(_ROOT_MODELS, MODEL_FILE), os.path.join(_ROOT_MODELS, EVAL_FILE)]
LIVE = os.environ.get("AUSHADHI_LIVE") == "1"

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
CACHE_FILE = os.path.join(APP, "cache", "sections.jsonl")
LEGACY_CACHE = os.path.join(APP, "cache", "live.jsonl")

LANG_CHOICES = [("English", "en"), ("ಕನ್ನಡ (Kannada)", "kn"), ("हिन्दी (Hindi)", "hi")]
MAX_QUESTION = 300


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# ---- data ----
# Also guard against older data bundles containing an industrial raw-material label.
SECTIONS = [r for r in read_jsonl(os.path.join(DATA, "sections.jsonl")) if r["medicine_id"] != "framycetin"]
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
for path in (LEGACY_CACHE, CACHE_FILE):
    if os.path.exists(path):
        for c in read_jsonl(path):
            if not c.get("question") and c.get("id") in BY_ID:
                _cache[c["key"]] = c


def cache_key(prompt):
    return hashlib.sha256((MODEL_SHA256 + "\n" + json.dumps(SAMPLING, sort_keys=True) + "\n" + prompt)
                          .encode("utf-8")).hexdigest()[:24]


def cache_put(rec):
    if rec.get("question"):
        return
    _cache[rec["key"]] = rec
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    with open(CACHE_FILE, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def prepared_example(row, lang, question=None):
    if question or not row or row.get("n_chunks") != 1:
        return None
    example = PREPARED.get(row["id"])
    if not example or row["text"] != example["source"]:
        return None
    text = example[lang]
    return text if displayable(row["text"], lang, text) else None


def concepts_match(source, lang, body, question=False):
    """Same narrow signals as the phone. A question can cover just one symptom."""
    source, body = source.lower(), body.lower().replace("़", "")
    infections = {"kn": ("ಸೋಂಕ", "ಇನ್ಫೆಕ್ಷ"), "hi": ("संक्रमण", "इन्फेक्शन", "इंफेक्शन"), "en": ("infection",)}
    terms = ("infect", "fungal", "fungus", "bacteri", "viral", "virus", "sepsis")
    if any(s in body for s in infections[lang]) and not any(s in source for s in terms):
        return False
    if not question and all(s in source for s in ("common cold", "temporarily", "fever")):
        cold, fever = {"kn": (("ನೆಗಡಿ", "ಶೀತ"), ("ಜ್ವರ",)), "hi": (("जुकाम", "सर्दी"), ("बुखार", "ज्वर")),
                       "en": (("cold",), ("fever",))}[lang]
        return any(s in body for s in cold) and any(s in body for s in fever)
    return True


def displayable(source, lang, text, question=False):
    """Conservative screen for live output. It cannot verify meaning."""
    closing = {
        "en": "Ask your doctor or pharmacist if you have any questions.",
        "kn": "ಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ.",
        "hi": "कोई भी सवाल हो तो अपने डॉक्टर या फार्मासिस्ट से पूछें।",
    }[lang]
    if not text.strip().endswith("\n" + closing):
        return False
    body = text.strip()[:-len(closing)].strip()
    script = {"en": r"[A-Za-z]", "hi": r"[\u0900-\u097f]", "kn": r"[\u0c80-\u0cff]"}[lang]
    letters = sum(c.isalpha() for c in re.findall(script, body))
    if letters < 3 or letters * 3 < sum(c.isalpha() for c in body) or "मिलाकर हुज्जत" in body.replace("़", ""):
        return False
    if not concepts_match(source, lang, body, question):
        return False

    def quantities(s):
        return {re.sub(r"\s+", "", q) for q in re.findall(
            r"(?:\d+(?:\.\d+)?|\.\d+)\s*(?:mcg|µg|μg|mg|g|mL|ml|L|IU|units?|%)(?:/(?:kg|mL|ml|day|hr|h))?(?![A-Za-z])", s)}
    return (set(re.findall(r"\d+(?:\.\d+)?", body)) <= set(re.findall(r"\d+(?:\.\d+)?", source))
            and quantities(body) <= quantities(source))


def generate(row, lang, question):
    """Yield (text_so_far, stats) for one explanation; uses the disk cache when it has this exact prompt."""
    msg = user_message(row, lang, question or None)
    key = cache_key(msg)
    if not question and key in _cache and displayable(row["text"], lang, _cache[key]["output"]):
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
        first, text, n, finish = None, "", 0, None
        for ch in llm.create_completion(prompt, stream=True, stop=STOP, **SAMPLING):
            finish = ch["choices"][0].get("finish_reason") or finish
            piece = ch["choices"][0]["text"]
            n += 1
            if first is None:
                first = time.time() - t0
            text += piece
            dt = time.time() - t0 - first
            yield "", f"generating live… {n} tokens, first token {first:.1f} s, " \
                                f"{(n - 1) / dt if dt > 0 else 0:.1f} tok/s"
        total = time.time() - t0
        tok_s = (n - 1) / (total - first) if first is not None and total > first else 0.0
    out = text.strip()
    if not out or finish != "stop":
        yield "", "Incomplete explanation. Try a shorter question or another section."
        return
    if not displayable(row["text"], lang, out, question=bool(question)):
        yield "", "blocked"
        return
    if not question:
        cache_put({"key": key, "id": row["id"], "lang": lang, "output": out,
                   "n_tokens": n, "first_s": first or 0.0, "tok_s": tok_s, "total_s": total,
                   "time": time.strftime("%Y-%m-%d %H:%M:%S")})
    yield out, f"generated live: {n} tokens, first token {first or 0:.1f} s, {tok_s:.1f} tok/s, {total:.0f} s total"


# ---- UI text ----
SAFETY = ("**Explains the official label only. Not medical advice.** Labels are US FDA labels; doses and brands can "
          "differ in India. Kannada/Hindi explanations can contain wrong medical terms: check with your doctor or "
          "pharmacist.")

APP_URL = "https://github.com/A-shlesh/aushadhi/releases/tag/v1.0"
MODEL_URL = "https://huggingface.co/ashlesh-shetty/aushadhi-4b"
DATA_URL = "https://huggingface.co/datasets/ashlesh-shetty/aushadhi-4b-data"
SAVED_NOTICE = {  # shown at the top whenever live mode is off
    "en": f"**Saved model output.** This page shows answers the model gave earlier. Nothing is generated live here. "
          f"One example (Paracetamol, Uses) was prepared in advance and is labelled.\n\n"
          f"**To test your own label,** download the [Android app]({APP_URL}) and the [model file]({MODEL_URL}), or run the "
          f"model on a computer. The [dataset]({DATA_URL}) is public too.",
    "kn": f"**ಉಳಿಸಿದ ಮಾಡೆಲ್ ಉತ್ತರಗಳು (Saved model output).** ಇವು ಮಾಡೆಲ್ ಈ ಮೊದಲೇ ನೀಡಿದ ಉತ್ತರಗಳು. ಇಲ್ಲಿ ಹೊಸ ಉತ್ತರ ತಯಾರಾಗುವುದಿಲ್ಲ.\n\n"
          f"**ನಿಮ್ಮ ಸ್ವಂತ ಲೇಬಲ್ ಪರೀಕ್ಷಿಸಲು** [Android ಆ್ಯಪ್]({APP_URL}) ಮತ್ತು [ಮಾಡೆಲ್ ಫೈಲ್]({MODEL_URL}) ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ. "
          f"[ಡೇಟಾಸೆಟ್]({DATA_URL}) ಕೂಡ ಲಭ್ಯವಿದೆ.",
    "hi": f"**सहेजे गए मॉडल के जवाब (Saved model output).** ये जवाब मॉडल ने पहले दिए थे। यहाँ नया जवाब नहीं बनता।\n\n"
          f"**अपना लेबल जाँचने के लिए** [Android ऐप]({APP_URL}) और [मॉडल फ़ाइल]({MODEL_URL}) डाउनलोड करें। "
          f"[डेटासेट]({DATA_URL}) भी उपलब्ध है।",
}

ENGLISH_NOTE = ("*English version: the same model explains the same label section in English (for test-set rows, "
                "its saved English output; for live rows, generated the same way). It is not a translation of the "
                "text on the left, so wording and details can differ.*")

HOW_BUILT = """
**What it is.** A 4B model (Qwen3.5 4B, fine-tuned with Adaption AutoScientist) that restates one section of an
official medicine label in plain English, Kannada or Hindi. It runs offline on an Android phone (4-bit GGUF, 2.7 GB).
It is trained to only restate the label, end with an "ask your doctor or pharmacist" line, and refuse personal-advice
questions (it refused all 45 unsafe test questions; it can still miss others).

**Data.** 204 medicines from India's National List of Essential Medicines 2022, matched to public-domain US FDA
labels (openFDA). This demo omits one industrial label. Training explanations were made with Adaption's Adaptive Data tools and filtered by our rule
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

**Blind AI judge** (Qwen 3.5 397B on Adaption; 150 test pairs, each in both orders): Aushadhi won or tied in English
**74.0%**, Kannada **88.0%**, Hindi **80.0%**, overall **80.7%**. It still found meaning
slips in many answers from both models, mostly in Kannada and Hindi. Some are small, like a typo or an added medicine
name, but some change a medical term. Always check the original English label. A human sheet was filled in too, but is not used as evidence: its picks were partly guessed.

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
.saved {border-left: 4px solid #3a8fa8; padding: 6px 12px; background: rgba(58, 143, 168, 0.12);}
.saved .saved, .safety .safety {border-left: 0; padding: 0; background: none;}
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

    prepared = prepared_example(row, lang, question)
    if prepared:
        hide = gr.update(visible=False, value="")
        en = prepared_example(row, "en") if need_en else ""
        yield row["text"], prepared, gr.update(visible=need_en, value=en), hide, hide, "prepared"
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


def medicine_choices(lang):
    choices = []
    for name in MED_CHOICES:
        mid = next(iter(MEDS[name].values()))[0]["medicine_id"]
        native = UI["spellings"].get(mid)
        display = name if lang == "en" or not native else f"{name} · {native[0 if lang == 'kn' else 1]}"
        choices.append((display + (" ★" if name in TEST_MEDS else ""), name))
    return sorted(choices, key=lambda pair: not LIVE and pair[1] not in TEST_MEDS)


def selection(lang, med, sec=None, part=None):
    t = lambda key: ui(lang, key)
    med = med if med in MEDS else ("Warfarin" if "Warfarin" in MEDS else MED_CHOICES[0])
    sections = [(t("section_" + key) + (" ★" if TEST_MARK in title else ""), key)
                for title, key in section_choices(med)]
    if sec not in MEDS.get(med, {}):
        sec = next((k for label, k in sections if "★" in label), sections[0][1])
    rows = MEDS[med][sec]
    parts = [(f"{t('part')} {i+1}/{len(rows)}" + (" ★" if r["id"] in TEST_CHUNKS else "")
              + " · " + r["text"][:52] + "…", r["id"]) for i, r in enumerate(rows)]
    if part not in {k for _, k in parts}:
        part = next((k for label, k in parts if "★" in label), parts[0][1])
    questions = example_questions(part, lang)
    prepared = prepared_example(BY_ID[part], lang)
    return (gr.update(choices=sections, value=sec, label=t("choose_section")),
            gr.update(choices=parts, value=part, visible=len(parts)>1, label=t("which_part")),
            gr.update(choices=[(t("blank"), "")] + [(q,q) for q in questions],
                      value="", visible=bool(questions), label=t("example")),
            gr.update(value="", interactive=LIVE, visible=LIVE, label=t("optional"), placeholder=t("hint")),
            gr.update(value=BY_ID[part]["text"], label=t("us_excerpt")),
            gr.update(value="", label=t("explanation") if prepared else t("explanation") + " · Aushadhi 4B"),
            gr.update(value="", visible=False, label=t("separate")),
            gr.update(value="", visible=False, label=t("base") + " · Qwen3.5 4B"),
            gr.update(value="", visible=False, label=t("base") + " · English"),
            t("prepared") if prepared else "" if LIVE or part in TEST_CHUNKS else t("unavailable"))


def screen(lang, med, sec, part, draft=""):
    t = lambda key: ui(lang, key)
    controls = list(selection(lang, med, sec, part))
    if LIVE:
        controls[3]["value"] = draft or ""
    return (*controls,
            gr.update(label=t("medicine"), choices=medicine_choices(lang), value=med),
            gr.update(label=t("compare")), gr.update(value=t("explain")),
            "# Aushadhi · " + t("intro"), t("caution") + " " + t("us_note"),
            t("live" if LIVE else "saved"), t("separate"),
            HOW_BUILT if lang == "en" else "\n\n".join([t("about_work"), t("about_limits"), t("evaluation_note")]),
            SAVED_NOTICE[lang])


def respond(part, lang, question, example, compare):
    question = question if LIVE else example
    if len((question or "").strip()) > MAX_QUESTION:
        hide = gr.update(value="", visible=False)
        yield BY_ID.get(part, {}).get("text", ""), "", hide, hide, hide, ui(lang, "ask_long")
        return
    saved = SAVED_KEY.get((part, lang, (question or "").strip()))
    for label, answer, en, base, base_en, status in run(part, lang, question, compare):
        if saved:
            message = ui(lang, "mode")
            if not saved["ours_pass"]:
                message += " · " + ui(lang, "failed")
            if compare and not saved["base_pass"]:
                message += " · " + ui(lang, "base") + " — " + ui(lang, "failed")
        elif status == "prepared":
            message = ui(lang, "prepared") + " · " + ui(lang, "prepared_note")
        elif "generating live" in status:
            message = ui(lang, "writing")
        elif "blocked" in status:
            message = ui(lang, "blocked")
        elif "Incomplete" in status:
            message = ui(lang, "partial")
        else:
            message = ui(lang, "finished" if answer else "unavailable")
        yield label, answer, en, base, base_en, message


def build():
    initial = "Warfarin" if "Warfarin" in MEDS else MED_CHOICES[0]
    initial_section = on_med(initial)["value"]
    initial_part = on_section(initial, initial_section)["value"]
    with gr.Blocks(title="Aushadhi · ಔಷಧಿ · औषधि") as demo:
        title = gr.Markdown("# Aushadhi")
        lang = gr.Radio([("English", "en"), ("ಕನ್ನಡ", "kn"), ("हिन्दी", "hi")],
                        value="en", label="Language · ಭಾಷೆ · भाषा")
        notice = gr.Markdown(SAVED_NOTICE["en"], visible=not LIVE, elem_classes=["saved"])
        caution = gr.Markdown(SAFETY, elem_classes=["safety"])
        mode = gr.Markdown()
        with gr.Row():
            with gr.Column(scale=1):
                med = gr.Dropdown(medicine_choices("en"), value=initial, label="Medicine", interactive=True)
                sec = gr.Dropdown(section_choices(initial), value=initial_section, label="Section", interactive=True)
                part = gr.Dropdown(part_choices(initial, initial_section), value=initial_part, visible=False, interactive=True)
                examples = gr.Dropdown([], visible=False, interactive=True)
                question = gr.Textbox(lines=2, max_lines=4, visible=LIVE)
                compare = gr.Checkbox(value=False, label="Compare with base model")
                btn = gr.Button("Explain", variant="primary")
                label = gr.Textbox(lines=9, max_lines=24, interactive=False, elem_classes=["label"])
            with gr.Column(scale=2):
                status = gr.Markdown()
                with gr.Row():
                    out = gr.Textbox(lines=12, max_lines=30, interactive=False, elem_classes=["out"])
                    out_en = gr.Textbox(lines=12, max_lines=30, interactive=False, visible=False, elem_classes=["out"])
                with gr.Row():
                    base = gr.Textbox(lines=12, max_lines=30, interactive=False, visible=False, elem_classes=["out"])
                    base_en = gr.Textbox(lines=12, max_lines=30, interactive=False, visible=False, elem_classes=["out"])
                note = gr.Markdown()
                with gr.Accordion("Aushadhi · 4B", open=False):
                    about = gr.Markdown()
        answers = [label, out, out_en, base, base_en, status]
        panels = [sec, part, examples, question, *answers]
        whole = [*panels, med, compare, btn, title, caution, mode, note, about, notice]
        inputs = [lang, med, sec, part]
        job = btn.click(respond, [part, lang, question, examples, compare], answers, concurrency_limit=1)
        med.input(lambda l, m: selection(l, m), [lang, med], panels, cancels=[job])
        sec.input(lambda l, m, s: selection(l, m, s), [lang, med, sec], panels, cancels=[job])
        part.input(selection, inputs, panels, cancels=[job])
        lang.input(screen, [*inputs, question], whole, cancels=[job])
        def clear_answers():
            hide = gr.update(value="", visible=False)
            return "", hide, hide, hide, ""
        examples.input(lambda q: (q or "", *clear_answers()), examples, [question, *answers[1:]], cancels=[job])
        question.input(clear_answers, outputs=answers[1:], cancels=[job], queue=False)
        demo.load(screen, inputs, whole)
    return demo


if __name__ == "__main__":
    if LIVE and os.environ.get("AUSHADHI_PRELOAD", "1") == "1":
        threading.Thread(target=get_llm, daemon=True).start()
    build().queue(default_concurrency_limit=1).launch(
        server_name=os.environ.get("HOST") or ("0.0.0.0" if os.environ.get("SPACE_ID") else "127.0.0.1"), css=CSS)
