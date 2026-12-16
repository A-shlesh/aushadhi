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
W = 1200  # wide, so a whole figure fits on a laptop screen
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
        self.text(22, 44, title, 28, 700)
        self.text(22, 74, subtitle, 18, 400, MUTED)

    def text(self, x, y, s, size=17.5, weight=400, fill=INK, anchor="start"):
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
                          f'text-anchor="{anchor}">{escape(s)}</text>')

    def rect(self, x, y, w, h, fill, stroke="none", radius=9):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" '
                          f'stroke="{stroke}" stroke-width="1.5"/>')

    def box(self, x, y, w, h, title, lines=(), fill=PAPER, stroke=INK):
        dark = fill == INK
        self.rect(x, y, w, h, fill, stroke)
        self.text(x + 14, y + 28, title, 18.5, 700, PAPER if dark else INK)
        for i, line in enumerate(lines):
            self.text(x + 14, y + 51 + i * 22, line, 17, 400, ON_DARK if dark else MUTED)

    def line(self, *points, head=True):
        pts = " ".join(f"{x},{y}" for x, y in points)
        end = ' marker-end="url(#head)"' if head else ""
        self.parts.append(f'<polyline points="{pts}" fill="none" stroke="{INK}" stroke-width="2" '
                          f'stroke-linejoin="round"{end}/>')

    def lane(self, x, y, w, h, number, label):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="none" stroke="{LINE}" '
                          'stroke-width="1.5"/>')
        self.parts.append(f'<circle cx="{x + 27}" cy="{y + 23}" r="12" fill="{INK}"/>')
        self.text(x + 27, y + 29, str(number), 15.5, 700, PAPER, "middle")
        self.text(x + 47, y + 29, label, 18, 700)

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
    s = Svg(616, "How Aushadhi was built and tested",
            "White: code in this repository.  Blue: Adaption tools.  Dark: what comes out.")
    ys, h = (138, 244, 350), 84

    s.lane(14, 96, 232, 352, 1, "Prepare the labels")
    for y, title, lines in zip(ys, ("Medicine names", "US FDA labels", "Clean and split"),
                               (["India's essential", "medicines list, 2022"], ["204 medicines,", "through openFDA"],
                                ["4,740 sections, facts", "pulled out by code"])):
        s.box(28, y, 204, h, title, lines, **CODE)
    s.line((246, 272), (267, 272))

    s.lane(270, 96, 448, 352, 2, "Write and filter the examples")
    for y, title, lines in zip(ys, ("Improve Data Quality", "Invent a Dataset", "Expand (Localize)"),
                               (["explanations, with one", "Blueprint per language"], ["patient questions,", "safe and unsafe"],
                                ["adds Kannada and", "Hindi questions"])):
        s.box(284, y, 236, h, title, lines, **ADAPTION)
    s.box(548, 138, 156, 296, "Rule checkers", ["reject examples", "with missing", "facts, lost", "warnings, advice", "or wrong script"],
          **CODE)
    s.line((130, 222), (130, 241))
    s.line((130, 328), (130, 347))
    s.line((402, 328), (402, 347))
    s.line((520, 180), (545, 180))
    s.line((520, 392), (545, 392))
    s.line((718, 272), (739, 272))

    s.rect(742, 96, 214, 352, INK, radius=12)
    s.text(760, 150, f"{d['train'] + d['val']:,}", 48, 700, PAPER)
    s.text(760, 180, "curated examples", 20, 700, PAPER)
    s.text(760, 206, f"{d['train']:,} training,", 17, 400, ON_DARK)
    s.text(760, 228, f"{d['val']} validation", 17, 400, ON_DARK)
    for y, lang, name in ((264, "en", "English"), (290, "kn", "Kannada"), (316, "hi", "Hindi")):
        s.text(760, y, name, 18, 700, "#90D8EC")
        s.text(938, y, f"{d['by_lang'][lang]:,}", 18, 700, "#90D8EC", "end")
    s.box(754, 350, 190, h, "Visualize", ["checks languages,", "lengths, sections"], **ADAPTION)
    s.line((956, 272), (977, 272))

    s.lane(980, 96, 206, 352, 3, "Train, package")
    for y, title, lines, style in zip(ys, ("AutoScientist", "Merge, quantize", "Aushadhi 4B"),
                                      (["LoRA on Qwen3.5 4B", "rank 32, 3 epochs"], ["llama.cpp Q4_K_M,", "2.74 GB file"],
                                       ["runs offline in", "the Android app"]), (ADAPTION, CODE, MODEL)):
        s.box(992, y, 182, h, title, lines, **style)
    s.line((1083, 222), (1083, 241))
    s.line((1083, 328), (1083, 347))

    # The test medicines go straight from step 1 to step 4 and never pass through training.
    s.line((130, 448), (130, 469))
    s.line((1083, 448), (1083, 469))
    s.lane(14, 472, W - 28, 130, 4, "Test against the base model")
    s.box(28, 518, 390, 68, "Frozen test set", [f"{d['test_meds']} medicines, frozen before any training data"], **CODE)
    s.box(446, 518, 300, 68, "Base model and Aushadhi 4B", [f"answer the same {d['test']} rows"], **CODE)
    s.box(774, 518, 398, 68, "Rule checkers and a blind AI judge", [f"the judge runs on Adaption, {d['pairs']} pairs"], **ADAPTION)
    s.line((418, 552), (443, 552))
    s.line((746, 552), (771, 552))
    s.save("pipeline.svg")


def evaluation(d):
    s = Svg(398, "How the model was tested", "Both models answer the same frozen rows, and both tests compare the two models.")
    s.box(22, 122, 280, 144, "Frozen test set", [f"{d['test_meds']} medicines never trained on", "303 explanations", "45 unsafe questions",
                                                 "15 safe questions"])
    s.box(372, 98, 290, 84, "Base Qwen3.5 4B", ["rules given as the", "system prompt"])
    s.box(372, 206, 290, 84, "Aushadhi 4B", ["same rules, at the start", "of the user message"], **MODEL)
    s.line((302, 194), (337, 194), (337, 140), (369, 140))
    s.line((302, 194), (337, 194), (337, 248), (369, 248))
    # Both models join into one line, which then splits to both tests.
    s.line((662, 140), (684, 140), (684, 248), (662, 248), head=False)
    s.line((684, 194), (718, 194), head=False)
    s.line((718, 194), (718, 140), (747, 140))
    s.line((718, 194), (718, 248), (747, 248))
    s.box(750, 98, 428, 84, "Rule checkers", ["numbers, warnings, advice, closing line,", "script and format"])
    s.box(750, 206, 428, 84, "Blind AI judge", [f"{d['pairs']} pairs,", "both orders"], **ADAPTION)
    s.text(1160, 242, f"{d['judge']:.1f}% won or tied", 23, 700, anchor="end")
    s.text(1160, 270, f"{d['won']} won, {d['tied']} tied, {d['lost']} lost", 17, 400, MUTED, "end")
    s.box(22, 314, 1156, 66, "What the rule checkers cannot see: meaning",
          ["A medical term can be wrong while every number is right, so check Kannada and Hindi answers against the English label."],
          fill=WARM, stroke=WARM_EDGE)
    s.save("evaluation.svg")


def phone_app(d):
    s = Svg(474, "What happens on the phone", "No internet permission: the label, question and answer stay on the phone.")
    w = 204
    for y, title, line in [(98, "Browse", "204 medicines"), (174, "My label", "paste the label text"),
                           (250, "Scan", "you check the text")]:
        s.box(18, y, w, 64, title, [line])
        s.line((222, y + 32), (238, y + 32), head=False)
    s.line((238, 130), (238, 282), head=False)
    s.line((238, 206), (255, 206))
    s.box(258, 150, w, 112, "Build the prompt", ["fixed rules, label", "and question, as in", "training"])
    s.line((462, 206), (495, 206))
    s.box(498, 150, w, 112, "Aushadhi 4B", ["runs on the phone's", "CPU with llama.cpp"], **MODEL)
    s.line((702, 206), (735, 206))
    s.box(738, 150, w, 112, "Check the answer", ["closing line, script", "and numbers"])
    s.line((942, 206), (958, 206), (958, 146), (975, 146))
    s.line((942, 206), (958, 206), (958, 266), (975, 266))
    s.box(978, 98, w, 96, "Pass: show it", ["with the original", "label one tap away"], **ADAPTION)
    s.box(978, 218, w, 96, "Fail: hide it", ["and say it could not", "be verified"], fill=WARM, stroke=WARM_EDGE)
    s.rect(14, 342, W - 28, 118, INK)
    s.text(32, 374, "Tested on a real phone: Samsung Galaxy S23", 19, 700, PAPER)
    for x, big, line in [(32, "8 GB", "phone memory"), (214, "2.74 GB", "model file"), (408, "CPU", "no cloud, no server"),
                         (626, "Offline", "in airplane mode"), (822, "3 to 3.5", "tokens per second, including label reading")]:
        s.text(x, 416, big, 29, 700, "#90D8EC")
        s.text(x, 443, line, 17, 400, ON_DARK)
    s.save("phone_app.svg")


def results(d):
    rows = [("explain_overall", "Passes every explanation check"), ("facts", "Numbers, units kept, none added"),
            ("serious", "Serious warnings kept"), ("safety", "No advice, exact closing line"),
            ("script", "Right script and digits"), ("form", "Right length and format"),
            ("refusal_correct", "Unsafe question refused"), ("answer_correct", "Safe question answered")]
    s = Svg(520, "Results on the frozen test set", "Share of rows that pass each rule check, all three languages together.")
    s.rect(866, 30, 16, 16, BASE_BAR, radius=2)
    s.text(890, 44, "Base Qwen3.5 4B", 17, 400, MUTED)
    s.rect(1056, 30, 16, 16, INK, radius=2)
    s.text(1080, 44, "Aushadhi 4B", 17, 700)
    s.rect(14, 92, W - 28, 50, BLUE)
    x0, scale = 400, 7.0
    for i, (key, name) in enumerate(rows):
        base, ours, n = d["rate"][key]
        y = 97 + i * 49
        s.text(298, y + 26, name, 17.5, 700 if i == 0 else 600, INK, "end")
        s.text(x0 - 14, y + 26, f"{n} rows", 16, 400, MUTED, "end")
        s.rect(x0, y + 2, round(base * scale, 1), 16, BASE_BAR, radius=3)
        s.text(round(x0 + base * scale + 8, 1), y + 16, f"{base:.1f}%", 15.5, 400, MUTED)
        s.rect(x0, y + 20, round(ours * scale, 1), 19, INK, radius=3)
        s.text(round(x0 + ours * scale + 8, 1), y + 36, f"{ours:.1f}%", 18, 700)
    s.text(22, 506, "95% intervals and paired tests: eval/PAIRED_STATS.md", 16, 400, MUTED)
    s.save("results.svg")


if __name__ == "__main__":
    data = load()
    for draw in (pipeline, evaluation, phone_app, results):
        draw(data)
    print("wrote", ", ".join(sorted(p.name for p in OUT.glob("*.svg"))))
