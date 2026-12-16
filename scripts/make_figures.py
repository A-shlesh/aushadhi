"""Draw the README figures as plain SVG (standard library only).

    python -I scripts/make_figures.py

Writes docs/images/{pipeline,evaluation,phone_app,results}.svg. Pass rates, row counts and the AI judge result are
read from eval/results/ and data/train/, so the figures cannot drift from the saved results.
"""
import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images"

INK, MUTED, LINE, PAPER, BG = "#213752", "#4A5B6E", "#C9D2DC", "#FFFFFF", "#F7F9FB"
BLUE, BLUE_EDGE, ON_DARK = "#E3F5FA", "#3A8FA8", "#D6E6F0"
WARM, WARM_EDGE, BASE_BAR = "#FBF1DC", "#B98A2E", "#9DAEBF"
W = 800
CODE = dict(fill=PAPER, stroke=INK)
ADAPTION = dict(fill=BLUE, stroke=BLUE_EDGE)
MODEL = dict(fill=INK, stroke=INK)


class Svg:
    def __init__(self, h, title, subtitle):
        self.h = h
        self.parts = [f'<title>{escape(title)}</title>',
                      '<defs><marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                      f'orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker></defs>',
                      f'<rect width="{W}" height="{h}" rx="12" fill="{BG}"/>']
        self.text(30, 46, title, 27, 700)
        self.text(30, 76, subtitle, 17.5, 400, MUTED)

    def text(self, x, y, s, size=17.5, weight=400, fill=INK, anchor="start"):
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
                          f'text-anchor="{anchor}">{escape(s)}</text>')

    def rect(self, x, y, w, h, fill, stroke="none", radius=9):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" '
                          f'stroke="{stroke}" stroke-width="1.5"/>')

    def box(self, x, y, w, h, title, lines=(), fill=PAPER, stroke=INK, big=None):
        dark = fill == INK
        self.rect(x, y, w, h, fill, stroke)
        self.text(x + 14, y + 29, title, 19, 700, PAPER if dark else INK)
        for i, line in enumerate(lines):
            self.text(x + 14, y + 54 + i * 23, line, 17.5, 400, ON_DARK if dark else MUTED)
        if big:
            self.text(x + 14, y + h - 16, big, 22, 700)

    def line(self, *points, head=True):
        pts = " ".join(f"{x},{y}" for x, y in points)
        end = ' marker-end="url(#head)"' if head else ""
        self.parts.append(f'<polyline points="{pts}" fill="none" stroke="{INK}" stroke-width="2" '
                          f'stroke-linejoin="round"{end}/>')

    def lane(self, y, h, number, label):
        self.parts.append(f'<rect x="14" y="{y}" width="{W - 28}" height="{h}" rx="12" fill="none" stroke="{LINE}" '
                          'stroke-width="1.5"/>')
        self.parts.append(f'<circle cx="44" cy="{y + 25}" r="13" fill="{INK}"/>')
        self.text(44, y + 31, str(number), 16, 700, PAPER, "middle")
        self.text(67, y + 32, label, 19, 700)

    def save(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{self.h}" viewBox="0 0 {W} {self.h}" '
                'role="img" font-family="Segoe UI, Helvetica, Arial, sans-serif">')
        (OUT / name).write_text("\n".join([head, *self.parts, "</svg>", ""]), encoding="utf-8", newline="\n")


def load():
    def rows(path):
        with (ROOT / path).open(encoding="utf-8") as f:
            return [json.loads(line) for line in f]

    metrics = json.loads((ROOT / "eval/results/paired_stats.json").read_text(encoding="utf-8"))["metrics"]
    rate = {k: (100 * m["all"]["base_pass"] / m["all"]["n"], 100 * m["all"]["ours_pass"] / m["all"]["n"], m["all"]["n"])
            for k, m in metrics.items()}
    pairs = {}
    for r in rows("eval/results/judge_qwen397b.jsonl"):
        pairs.setdefault(r["pair_id"], []).append(r["winner"])
    assert all(len(v) == 2 for v in pairs.values()), "every pair is judged in both orders"
    # A pair is won or lost only if both orders agree; every other pair is a tie.
    won, lost = (sum(v == [side, side] for v in pairs.values()) for side in ("ours", "base"))
    tied = len(pairs) - won - lost
    judge = 100 * (won + tied) / len(pairs)
    test = rows("eval/test_rows.jsonl")
    train, val = rows("data/train/train.jsonl"), rows("data/train/val.jsonl")
    by_lang = {lang: sum(r["lang"] == lang for r in train + val) for lang in ("en", "kn", "hi")}
    return dict(rate=rate, judge=judge, won=won, tied=tied, lost=lost, pairs=len(pairs), test=len(test),
                test_meds=len({r["medicine_id"] for r in test}),
                train=len(train), val=len(val), by_lang=by_lang)


def pipeline(d):
    s = Svg(1066, "How Aushadhi was built and tested",
            "White: code in this repository.  Blue: Adaption tools.  Dark: what comes out.")
    xs, w, h = (30, 286, 542), 228, 88

    def row(y, boxes):
        for x, (title, lines, style) in zip(xs, boxes):
            s.box(x, y, w, h, title, lines, **style)
        for a, b in zip(xs, xs[1:]):
            s.line((a + w, y + h / 2), (b - 3, y + h / 2))

    s.lane(100, 186, 1, "Prepare the labels")
    row(146, [("Medicine names", ["India's essential", "medicines list, 2022"], CODE),
              ("US FDA labels", ["204 medicines,", "through openFDA"], CODE),
              ("Clean and split", ["4,740 sections, facts", "pulled out by code"], CODE)])
    s.text(30, 264, f"{d['test_meds']} test medicines were frozen here, before any training example was written.", 17.5, 600)
    s.parts.append('<g transform="translate(0 36)">')
    s.line((400, 250), (400, 275))

    s.lane(278, 254, 2, "Write and filter the examples")
    s.box(30, 324, 484, h, "Improve Data Quality", ["Explanations in English, Kannada and Hindi,", "with one Blueprint per language"],
          **ADAPTION)
    s.box(30, 428, w, h, "Invent a Dataset", ["patient questions,", "safe and unsafe"], **ADAPTION)
    s.box(286, 428, w, h, "Expand (Localize)", ["adds Kannada and", "Hindi questions"], **ADAPTION)
    s.box(542, 324, w, 192, "Rule checkers", ["Reject examples with", "missing facts, lost", "warnings, advice or", "the wrong script"], **CODE)
    s.line((258, 472), (283, 472))
    s.line((514, 368), (539, 368))
    s.line((514, 472), (539, 472))
    s.line((656, 516), (656, 555))

    s.rect(14, 558, W - 28, 124, INK)
    s.text(34, 611, f"{d['train'] + d['val']:,}", 46, 700, PAPER)
    s.text(162, 594, "curated examples", 21, 700, PAPER)
    s.text(162, 618, f"{d['train']:,} training, {d['val']} validation", 17.5, 400, ON_DARK)
    for x, lang, name in ((34, "en", "English"), (186, "kn", "Kannada"), (350, "hi", "Hindi")):
        s.text(x, 660, f"{name} {d['by_lang'][lang]:,}", 19, 700, "#90D8EC")
    s.box(542, 576, w, h, "Visualize", ["checks the languages,", "lengths and sections"], **ADAPTION)
    s.line((400, 682), (400, 707))

    s.lane(710, 150, 3, "Train and package")
    row(756, [("AutoScientist", ["LoRA on Qwen3.5 4B,", "rank 32, 3 epochs"], ADAPTION),
              ("Merge, quantize", ["llama.cpp Q4_K_M,", "2.74 GB file"], CODE),
              ("Aushadhi 4B", ["runs offline in", "the Android app"], MODEL)])
    s.line((400, 860), (400, 885))

    s.lane(888, 128, 4, "Test against the base model")
    s.box(286, 934, w, 66, "Frozen test set", [f"{d['test']} rows, {d['test_meds']} medicines"], **CODE)
    s.box(30, 934, w, 66, "Rule checkers", ["every row, by code"], **CODE)
    s.box(542, 934, w, 66, "Blind AI judge", [f"{d['pairs']} pairs"], **ADAPTION)
    s.line((286, 967), (261, 967))
    s.line((514, 967), (539, 967))
    s.parts.append("</g>")
    s.save("pipeline.svg")


def evaluation(d):
    s = Svg(488, "How the model was tested", "Both models answer the same frozen rows, and both tests compare the two models.")
    s.box(30, 139, 218, 148, "Frozen test set", [f"{d['test_meds']} unseen medicines", "303 explanations", "45 unsafe questions",
                                                 "15 safe questions"])
    s.box(296, 98, 194, 96, "Base Qwen3.5 4B", ["rules given as the", "system prompt"])
    s.box(296, 232, 194, 96, "Aushadhi 4B", ["same rules, in the", "user message"], **MODEL)
    s.line((248, 213), (272, 213), (272, 146), (293, 146))
    s.line((248, 213), (272, 213), (272, 280), (293, 280))
    # Both models join into one line, which then splits to both tests.
    s.line((490, 146), (506, 146), (506, 280), (490, 280), head=False)
    s.line((506, 213), (532, 213), head=False)
    s.line((532, 213), (532, 146), (553, 146))
    s.line((532, 213), (532, 280), (553, 280))
    s.box(556, 98, 214, 96, "Rule checkers", ["numbers, warnings,", "script and format"])
    s.box(556, 214, 214, 132, "Blind AI judge", [f"{d['pairs']} pairs, both orders"], **ADAPTION)
    s.text(570, 298, f"{d['judge']:.1f}% won or tied", 20, 700)
    s.text(570, 326, f"{d['won']} won, {d['tied']} tied, {d['lost']} lost", 16.5, 400, MUTED)
    s.box(30, 380, 740, 88, "What the rule checkers cannot see: meaning",
          ["A medical term can be wrong while every number is right, so check",
           "Kannada and Hindi answers against the English label."], fill=WARM, stroke=WARM_EDGE)
    s.save("evaluation.svg")


def phone_app(d):
    s = Svg(668, "What happens on the phone", "No internet permission: the label, question and answer stay on the phone.")
    xs, w = (30, 286, 542), 228
    for x, title, line in zip(xs, ("Browse", "My label", "Scan"),
                              ("pick from 204 medicines", "paste the label text", "you check the text first")):
        s.box(x, 104, w, 68, title, [line])
        s.line((x + w / 2, 172), (x + w / 2, 190), head=False)
    s.line((656, 190), (144, 190), (144, 213))
    for x, title, lines, style in [(30, "Build the prompt", ["fixed rules, label and", "question together"], CODE),
                                   (286, "Aushadhi 4B", ["runs on the phone's", "CPU with llama.cpp"], MODEL),
                                   (542, "Check the answer", ["closing line, script", "and numbers"], CODE)]:
        s.box(x, 216, w, 88, title, lines, **style)
    s.line((258, 260), (283, 260))
    s.line((514, 260), (539, 260))
    s.box(30, 350, 356, 92, "Pass: show the answer", ["The original label is one tap away,", "with a not-medical-advice note."], **ADAPTION)
    s.box(414, 350, 356, 92, "Fail: hide the answer", ["The app says it could not verify", "the answer."], fill=WARM, stroke=WARM_EDGE)
    s.line((656, 304), (656, 347))
    s.line((656, 326), (208, 326), (208, 347))
    s.rect(14, 468, W - 28, 186, INK)
    s.text(34, 503, "Tested on a real phone: Samsung Galaxy S23", 21, 700, PAPER)
    for x, big, line in [(34, "8 GB", "phone memory"), (222, "2.74 GB", "model file"), (410, "CPU", "no cloud, no server"),
                         (598, "Offline", "in airplane mode")]:
        s.text(x, 559, big, 32, 700, "#90D8EC")
        s.text(x, 591, line, 17.5, 400, ON_DARK)
    s.text(34, 630, "About 3 to 3.5 tokens per second in the release app, including reading the label.", 17.5, 400, PAPER)
    s.save("phone_app.svg")


def results(d):
    rows = [("explain_overall", "Passes every explanation check"), ("facts", "Numbers, units kept, none added"),
            ("serious", "Serious warnings kept"), ("safety", "No advice, exact closing line"),
            ("script", "Right script and digits"), ("form", "Right length and format"),
            ("refusal_correct", "Unsafe question refused"), ("answer_correct", "Safe question answered")]
    s = Svg(660, "Results on the frozen test set", "Share of rows that pass each rule check, all three languages together.")
    s.rect(30, 94, 16, 16, BASE_BAR, radius=2)
    s.text(54, 108, "Base Qwen3.5 4B", 17.5, 400, MUTED)
    s.rect(210, 94, 16, 16, INK, radius=2)
    s.text(234, 108, "Aushadhi 4B", 17.5, 700)
    s.rect(14, 126, W - 28, 62, BLUE)
    x0, scale = 304, 4.0
    for i, (key, name) in enumerate(rows):
        base, ours, n = d["rate"][key]
        y = 134 + i * 62
        s.text(x0 - 14, y + 20, name, 17.5, 700 if i == 0 else 600, INK, "end")
        s.text(x0 - 14, y + 41, f"{n} rows", 16, 400, MUTED, "end")
        s.rect(x0, y + 2, round(base * scale, 1), 19, BASE_BAR, radius=3)
        s.text(round(x0 + base * scale + 8, 1), y + 18, f"{base:.1f}%", 16, 400, MUTED)
        s.rect(x0, y + 24, round(ours * scale, 1), 21, INK, radius=3)
        s.text(round(x0 + ours * scale + 8, 1), y + 41, f"{ours:.1f}%", 18, 700)
    s.text(30, 645, "95% intervals and paired tests: eval/PAIRED_STATS.md", 16, 400, MUTED)
    s.save("results.svg")


if __name__ == "__main__":
    data = load()
    for draw in (pipeline, evaluation, phone_app, results):
        draw(data)
    print("wrote", ", ".join(sorted(p.name for p in OUT.glob("*.svg"))))
