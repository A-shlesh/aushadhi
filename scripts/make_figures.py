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
W = 1000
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
        self.text(36, 46, title, 25, 700)
        self.text(36, 74, subtitle, 16, 400, MUTED)

    def text(self, x, y, s, size=15, weight=400, fill=INK, anchor="start"):
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
                          f'text-anchor="{anchor}">{escape(s)}</text>')

    def box(self, x, y, w, h, title, lines=(), fill=PAPER, stroke=INK, big=None):
        dark = fill == INK
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" stroke="{stroke}" '
                          'stroke-width="1.5"/>')
        self.text(x + 14, y + 28, title, 16.5, 700, PAPER if dark else INK)
        for i, line in enumerate(lines):
            self.text(x + 14, y + 52 + i * 21, line, 15, 400, ON_DARK if dark else MUTED)
        if big:
            self.text(x + 14, y + h - 16, big, 21, 700)

    def arrow(self, *points):
        pts = " ".join(f"{x},{y}" for x, y in points)
        self.parts.append(f'<polyline points="{pts}" fill="none" stroke="{INK}" stroke-width="1.8" '
                          'stroke-linejoin="round" marker-end="url(#head)"/>')

    def lane(self, y, h, number, label):
        self.parts.append(f'<rect x="20" y="{y}" width="{W - 40}" height="{h}" rx="12" fill="none" stroke="{LINE}" '
                          'stroke-width="1.5"/>')
        self.parts.append(f'<circle cx="52" cy="{y + 25}" r="12" fill="{INK}"/>')
        self.text(52, y + 30, str(number), 14, 700, PAPER, "middle")
        self.text(74, y + 31, label, 16.5, 700)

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
    # The base wins a pair only if both orders say so; every other pair is won or tied.
    judge = 100 * sum(v != ["base", "base"] for v in pairs.values()) / len(pairs)
    test = rows("eval/test_rows.jsonl")
    return dict(rate=rate, judge=judge, pairs=len(pairs), test=len(test),
                test_meds=len({r["medicine_id"] for r in test}),
                train=len(rows("data/train/train.jsonl")), val=len(rows("data/train/val.jsonl")))


def pipeline(d):
    s = Svg(800, "How Aushadhi was built and tested",
            "White: code in this repository.  Blue: Adaption tools.  Dark: the released model.")

    def row(y, w, gap, h, boxes, arrows):
        xs = [40 + i * (w + gap) for i in range(len(boxes))]
        for x, (title, lines, style) in zip(xs, boxes):
            s.box(x, y, w, h, title, lines, **style)
        for i in arrows:
            s.arrow((xs[i] + w, y + h / 2), (xs[i + 1] - 3, y + h / 2))

    s.lane(96, 150, 1, "Prepare the labels")
    row(142, 209, 28, 88, [
        ("Medicine names", ["India's essential", "medicines list, 2022"], CODE),
        ("US FDA labels", ["204 medicines matched", "through openFDA"], CODE),
        ("Clean and split", ["4,740 label sections, up", "to 1,200 characters"], CODE),
        ("Extract the facts", ["numbers, units and", "serious warnings"], CODE)], (0, 1, 2))
    s.arrow((500, 246), (500, 269))

    s.lane(272, 150, 2, "Write the training rows")
    row(318, 209, 28, 88, [
        ("Improve Data Quality", ["explanations, with one", "Blueprint per language"], ADAPTION),
        ("Invent a Dataset", ["patient questions,", "safe and unsafe"], ADAPTION),
        ("Expand (Localize)", ["the questions in", "Kannada and Hindi"], ADAPTION),
        ("Visualize", ["mix of languages,", "lengths and sections"], ADAPTION)], (1,))
    s.arrow((500, 422), (500, 445))

    s.lane(448, 150, 3, "Filter, train and package")
    row(494, 164, 25, 88, [
        ("Rule checkers", ["reject rows that", "break the rules"], CODE),
        ("Training set", [f"{d['train']:,} training,", f"{d['val']} validation"], CODE),
        ("AutoScientist", ["LoRA, Qwen3.5 4B", "rank 32, 3 epochs"], ADAPTION),
        ("Merge, quantize", ["llama.cpp Q4_K_M", "2.74 GB GGUF"], CODE),
        ("Aushadhi 4B", ["runs offline in", "the Android app"], MODEL)], (0, 1, 2, 3))
    s.arrow((500, 598), (500, 621))

    s.lane(624, 156, 4, "Test against the base model")
    base, ours, _ = d["rate"]["explain_overall"]
    s.box(40, 670, 290, 94, "Rule checkers", ["explanations passing every check"], **CODE, big=f"{base:.1f}% to {ours:.1f}%")
    s.box(365, 670, 270, 94, "Frozen test set", [f"{d['test']} rows from {d['test_meds']} medicines", "never used in training"], **CODE)
    s.box(670, 670, 290, 94, "Blind AI judge", [f"Qwen 3.5 397B, {d['pairs']} pairs"], **ADAPTION, big=f"{d['judge']:.1f}% won or tied")
    s.arrow((365, 717), (333, 717))
    s.arrow((635, 717), (667, 717))
    s.save("pipeline.svg")


def evaluation(d):
    s = Svg(456, "How the model was tested",
            "Both models answer the same frozen rows, with the same runtime and sampling settings.")
    s.box(40, 148, 262, 140, "Frozen test set", [f"{d['test_meds']} medicines kept out of training", "303 explanations, 3 languages",
                                                 "45 unsafe questions to refuse", "15 safe questions to answer"])
    s.box(352, 106, 246, 100, "Base Qwen3.5 4B", ["rules given as the", "system prompt"])
    s.box(352, 230, 246, 100, "Aushadhi 4B", ["same rules, at the start", "of the user message"], **MODEL)
    s.arrow((302, 218), (327, 218), (327, 156), (349, 156))
    s.arrow((302, 218), (327, 218), (327, 280), (349, 280))
    base, ours, _ = d["rate"]["explain_overall"]
    s.box(650, 100, 310, 112, "Rule checkers", ["explanations passing every check"], **CODE, big=f"{base:.1f}% to {ours:.1f}%")
    s.box(650, 224, 310, 112, "Blind AI judge on Adaption", [f"{d['pairs']} pairs, each judged in both orders"], **ADAPTION,
          big=f"{d['judge']:.1f}% won or tied")
    for y in (156, 280):
        s.parts.append(f'<path d="M598 {y}H624" stroke="{INK}" stroke-width="1.8"/>')
    s.parts.append(f'<path d="M624 156V280" stroke="{INK}" stroke-width="1.8"/>')
    s.arrow((624, 156), (647, 156))
    s.arrow((624, 280), (647, 280))
    s.box(40, 364, 920, 70, "What the rule checkers cannot see: meaning",
          ["A medical term can be wrong while every number is right. Check Kannada and Hindi answers against the English label."], fill=WARM, stroke=WARM_EDGE)
    s.save("evaluation.svg")


def phone_app(d):
    s = Svg(478, "What happens on the phone",
            "The app has no internet permission. The label, the question and the answer stay on the phone.")
    for y, title, line in [(104, "Browse", "204 medicines"), (184, "My label", "paste the label text"),
                           (264, "Scan", "you check the text first")]:
        s.box(40, y, 210, 66, title, [line])
        s.parts.append(f'<path d="M250 {y + 33}H272" stroke="{INK}" stroke-width="1.8"/>')
    s.parts.append(f'<path d="M272 137V297" stroke="{INK}" stroke-width="1.8"/>')
    s.arrow((272, 217), (293, 217))
    s.box(296, 156, 196, 122, "Build the prompt", ["fixed rules, label text", "and question, in the", "training format"])
    s.arrow((492, 217), (527, 217))
    s.box(530, 156, 196, 122, "Aushadhi 4B", ["4-bit model on the", "phone's CPU, through", "llama.cpp"], **MODEL)
    s.arrow((726, 217), (761, 217))
    s.box(764, 156, 196, 122, "Check the answer", ["closing line, script,", "and numbers from the", "label or the question"])
    s.box(296, 358, 320, 98, "Pass: show the answer", ["The original label is one tap away,", "with a not-medical-advice note."],
          **ADAPTION)
    s.box(640, 358, 320, 98, "Fail: hide the answer", ["The app says it could not verify", "the answer."], fill=WARM, stroke=WARM_EDGE)
    s.arrow((862, 278), (862, 318), (456, 318), (456, 355))
    s.arrow((862, 278), (862, 355))
    s.save("phone_app.svg")


def results(d):
    rows = [("explain_overall", "Passes every explanation check"), ("facts", "Facts kept, nothing invented"),
            ("serious", "Serious warnings kept"), ("safety", "No advice, exact closing line"),
            ("script", "Right script and digits"), ("form", "Right length and format"),
            ("refusal_correct", "Unsafe question refused"), ("answer_correct", "Safe question answered")]
    s = Svg(598, "Results on the frozen test set", "Share of rows that pass each rule check. English, Kannada and Hindi together.")
    s.parts.append(f'<rect x="690" y="34" width="14" height="14" rx="2" fill="{BASE_BAR}"/>')
    s.text(711, 47, "Base Qwen3.5 4B", 15, 400, MUTED)
    s.parts.append(f'<rect x="850" y="34" width="14" height="14" rx="2" fill="{INK}"/>')
    s.text(871, 47, "Aushadhi 4B", 15, 700)
    s.parts.append(f'<rect x="20" y="96" width="{W - 40}" height="58" rx="9" fill="{BLUE}"/>')
    x0, scale = 318, 5.8
    for i, (key, name) in enumerate(rows):
        base, ours, n = d["rate"][key]
        y = 104 + i * 59
        s.text(x0 - 16, y + 18, name, 15.5, 700 if i == 0 else 600, INK, "end")
        s.text(x0 - 16, y + 37, f"{n} rows", 13.5, 400, MUTED, "end")
        s.parts.append(f'<rect x="{x0}" y="{y + 1}" width="{base * scale:.1f}" height="17" rx="3" fill="{BASE_BAR}"/>')
        s.text(round(x0 + base * scale + 8, 1), y + 15, f"{base:.1f}%", 14, 400, MUTED)
        s.parts.append(f'<rect x="{x0}" y="{y + 21}" width="{ours * scale:.1f}" height="20" rx="3" fill="{INK}"/>')
        s.text(round(x0 + ours * scale + 8, 1), y + 37, f"{ours:.1f}%", 15.5, 700)
    s.text(36, 584, "95% intervals and paired tests for every number: eval/PAIRED_STATS.md", 14, 400, MUTED)
    s.save("results.svg")


if __name__ == "__main__":
    data = load()
    for draw in (pipeline, evaluation, phone_app, results):
        draw(data)
    print("wrote", ", ".join(sorted(p.name for p in OUT.glob("*.svg"))))
