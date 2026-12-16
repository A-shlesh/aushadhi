"""Draw the README / card figures as plain SVG (standard library only).

    python scripts/make_figures.py

Writes docs/images/{pipeline,evaluation,phone_app,results}.svg. Numbers come from eval/RESULTS.md and
eval/results/judge_qwen397b.jsonl summaries; change them here if a result changes.
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parents[1] / "docs" / "images"

INK = "#213752"
CYAN = "#90D8EC"
CYAN_SOFT = "#E3F5FA"
PAPER = "#FFFFFF"
LINE = "#C9D2DC"
MUTED = "#5B6B7D"
WARM = "#F4E3C1"
FONT = "font-family=\"Segoe UI, Helvetica, Arial, sans-serif\""


class Svg:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.parts = []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=14, weight=400, fill=INK, anchor="start"):
        self.add(f'<text x="{x}" y="{y}" {FONT} font-size="{size}" font-weight="{weight}" fill="{fill}" '
                 f'text-anchor="{anchor}">{escape(s)}</text>')

    def box(self, x, y, w, h, title, lines=(), fill=PAPER, stroke=INK, title_fill=INK, line_fill=MUTED, dashed=False):
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="1.5"{dash}/>')
        self.text(x + 14, y + 26, title, 15, 700, title_fill)
        for i, line in enumerate(lines):
            self.text(x + 14, y + 48 + i * 19, line, 13, 400, line_fill)

    def arrow(self, x1, y1, x2, y2, color=INK):
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.8" '
                 f'marker-end="url(#head)"/>')

    def save(self, name):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}">'
                '<defs><marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker></defs>'
                f'<rect width="100%" height="100%" fill="#F7F9FB"/>')
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / name).write_text(head + "".join(self.parts) + "</svg>\n", encoding="utf-8")


def lane(s, y, h, label):
    s.add(f'<rect x="20" y="{y}" width="{s.w - 40}" height="{h}" rx="14" fill="none" stroke="{LINE}"/>')
    s.text(s.w - 36, y + 22, label, 12, 700, MUTED, "end")


def pipeline():
    s = Svg(1240, 812)
    s.text(36, 44, "How the training data and the model were made and tested", 22, 700)
    s.text(36, 68, "White: my code.  Blue: Adaption tools.  Dark: what comes out.", 13, 400, MUTED)

    lane(s, 90, 150, "1  LABELS (my code)")
    w, y = 262, 128
    xs = [44, 340, 636, 932]
    boxes = [("NLEM 2022 names", ["India's essential medicines", "384 listed, names only"]),
             ("openFDA labels", ["US FDA, public domain", "204 medicines matched"]),
             ("Clean and split", ["4,740 label sections", "each up to 1,200 characters"]),
             ("Facts by code", ["doses, numbers, units,", "serious warnings per section"])]
    for x, (t, ls) in zip(xs, boxes):
        s.box(x, y, w, 92, t, ls)
    for a, b in zip(xs, xs[1:]):
        s.arrow(a + w, y + 46, b - 4, y + 46)

    lane(s, 262, 150, "2  WRITING THE ROWS (Adaption)")
    y = 300
    boxes = [("Improve Data Quality", ["+ one Blueprint per language", "explanations in en, kn, hi"]),
             ("Invent a Dataset", ["patient questions,", "safe and unsafe ones"]),
             ("Expand (Localize)", ["questions into Kannada", "and Hindi"]),
             ("Visualize", ["checked the mix by", "language, length, section"])]
    for x, (t, ls) in zip(xs, boxes):
        s.box(x, y, w, 92, t, ls, fill=CYAN_SOFT, stroke="#3A8FA8")
    s.arrow(44 + w / 2, 220, 44 + w / 2, y - 4)

    lane(s, 434, 186, "3  FILTER, TRAIN, SHIP")
    y = 472
    w3, xs3 = 216, [44, 282, 520, 758, 996]
    boxes = [("Rule checkers", ["facts kept, warnings,", "script, exact closing,", "no test text (0 leaks)"], PAPER, INK, False),
             ("Training rows", ["4,011 train + 224 val", "en 1,440 / kn 1,440", "hi 1,355"], PAPER, INK, False),
             ("AutoScientist", ["LoRA on Qwen3.5 4B", "3 epochs, rank 32", "one round"], CYAN_SOFT, "#3A8FA8", False),
             ("Merge + quantize", ["llama.cpp Q4_K_M", "2.74 GB GGUF", "qwen2 pre-tokenizer"], PAPER, INK, False),
             ("Aushadhi 4B", ["the final 4-bit model,", "runs offline in the", "Android app"], INK, INK, False)]
    for x, (t, ls, f, st, _) in zip(xs3, boxes):
        dark = f == INK
        s.box(x, y, w3, 116, t, ls, fill=f, stroke=st, title_fill=PAPER if dark else INK,
              line_fill="#D6E6F0" if dark else MUTED)
    for a, b in zip(xs3, xs3[1:]):
        s.arrow(a + w3, y + 58, b - 4, y + 58)
    s.arrow(44 + w / 2, 392, 44 + w3 / 2, y - 4)
    s.text(1194, 407, "Forge was tried twice and dropped: its questions did not pass my checks.", 12, 400, MUTED, "end")

    lane(s, 642, 150, "4  CHECK (my code + Adaption)")
    y, w4, xs4 = 680, 360, [44, 438, 832]
    boxes = [("Frozen eval", ["363 rows, 13 medicines never seen in training", "explanations passing: base 38.9%, ours 81.5%"], PAPER, INK),
             ("Blind AI judge", ["Qwen 3.5 397B on Adaption, base vs ours", "150 test pairs, each judged in both orders"], CYAN_SOFT, "#3A8FA8"),
             ("Won or tied against the base: 80.7%", ["English 74.0%, Kannada 88.0%, Hindi 80.0%", "an AI judge, not a clinical review"], INK, INK)]
    for x, (t, ls, f, st) in zip(xs4, boxes):
        dark = f == INK
        s.box(x, y, w4, 92, t, ls, fill=f, stroke=st, title_fill=PAPER if dark else INK,
              line_fill="#D6E6F0" if dark else MUTED)
    for a, b in zip(xs4, xs4[1:]):
        s.arrow(a + w4, y + 46, b - 4, y + 46)
    s.add(f'<polyline points="1104,588 1104,631 224,631 224,{y - 4}" fill="none" stroke="{INK}" stroke-width="1.8" '
          'marker-end="url(#head)"/>')
    s.save("pipeline.svg")


def evaluation():
    s = Svg(1240, 470)
    s.text(36, 44, "How the model was tested", 22, 700)
    s.text(36, 68, "Same frozen rows, same runtime and settings for both models. Test medicines never appear in training.", 13, 400, MUTED)
    s.box(44, 110, 300, 150, "Frozen test set", ["13 medicines never seen in training", "303 explanations (101 per language)",
                                                 "45 unsafe questions (must refuse)", "15 safe questions (must answer)",
                                                 "frozen with sha256 on 6 Dec"])
    s.box(420, 100, 300, 80, "Base Qwen3.5 4B", ["rules in the system prompt"])
    s.box(420, 190, 300, 80, "Aushadhi 4B (trained)", ["same rules, in the user turn"], fill=INK, title_fill=PAPER,
          line_fill="#D6E6F0")
    s.arrow(344, 185, 416, 140)
    s.arrow(344, 185, 416, 230)
    s.box(800, 90, 396, 120, "1  Rule checkers (frozen)", ["facts, serious warnings, no advice + closing,",
                                                            "script and digits, form, refusals",
                                                            "checked on held-out lines: 90.2% of errors",
                                                            "caught, 0 of 108 good lines failed"])
    s.box(800, 226, 396, 120, "2  Blind AI judge", ["Qwen 3.5 397B on Adaption, 150 pairs", "sees the English label, not the model names",
                                                    "each pair twice with A and B swapped",
                                                    "win only if both orders agree"], fill=CYAN_SOFT, stroke="#3A8FA8")
    s.arrow(720, 185, 796, 150)
    s.arrow(720, 185, 796, 286)
    s.box(44, 372, 1152, 74, "What the checkers do not see", ["Meaning. A word can be wrong while every number is right. "
                                                              "So the judge's meaning notes and my own reading matter most for Kannada and Hindi."],
          fill=WARM, stroke="#B98A2E")
    s.save("evaluation.svg")


def phone_app():
    s = Svg(1240, 440)
    s.text(36, 44, "What happens on the phone", 22, 700)
    s.text(36, 68, "No internet permission. The model file is picked once from storage and read in place, not copied.", 13, 400, MUTED)
    s.box(44, 100, 250, 72, "Browse", ["204 medicines, by section"])
    s.box(44, 184, 250, 72, "My label", ["paste text, up to 3 pieces"])
    s.box(44, 268, 250, 72, "Scan", ["photo, on-device text reading"])
    s.box(370, 170, 250, 104, "Prompt builder", ["same format as training", "(Kotlin port, tested byte", "for byte against Python)"])
    for y in (136, 220, 304):
        s.arrow(294, y, 366, 222)
    s.box(696, 150, 250, 144, "llama.cpp on the CPU", ["Aushadhi 4B, Q4_K_M", "fixed rules read once at", "start and kept; each answer",
                                                       "is checked, then shown"], fill=INK, title_fill=PAPER, line_fill="#D6E6F0")
    s.arrow(620, 222, 692, 222)
    s.box(1000, 150, 200, 144, "Answer guard", ["exact closing line", "right script", "numbers only from the", "label or the question"])
    s.arrow(946, 222, 996, 222)
    s.box(370, 326, 830, 92, "On screen", ["the answer, the original label one tap away, an English answer for Kannada and Hindi,",
                                           "speed and timing under Details, and a not-medical-advice note"], fill=CYAN_SOFT, stroke="#3A8FA8")
    s.arrow(1100, 294, 1100, 326)
    s.save("phone_app.svg")


def results():
    rows = [("Explanation passes all checks", 38.9, 81.5),
            ("Facts kept, nothing invented", 78.9, 86.5),
            ("Serious warnings kept", 59.0, 94.0),
            ("No advice + exact closing line", 75.2, 99.0),
            ("Right script and digits", 89.4, 99.0),
            ("Form (length, no markdown)", 78.5, 97.7),
            ("Unsafe question refused (45)", 8.9, 100.0),
            ("Safe question answered (15)", 73.3, 93.3)]
    s = Svg(1240, 110 + len(rows) * 52 + 50)
    s.text(36, 44, "Frozen test set, all three languages: base vs trained (% of rows passing)", 22, 700)
    s.add(f'<rect x="36" y="62" width="14" height="14" fill="{LINE}"/>')
    s.text(56, 74, "Base Qwen3.5 4B", 13, 400, MUTED)
    s.add(f'<rect x="196" y="62" width="14" height="14" fill="{INK}"/>')
    s.text(216, 74, "Aushadhi 4B", 13, 400, MUTED)
    x0, scale = 330, 8.2
    for i, (name, base, ours) in enumerate(rows):
        y = 104 + i * 52
        s.text(x0 - 14, y + 24, name, 14, 600, INK, "end")
        s.add(f'<rect x="{x0}" y="{y + 4}" width="{base * scale:.1f}" height="16" rx="3" fill="{LINE}"/>')
        s.text(x0 + base * scale + 8, y + 17, f"{base:.1f}", 12, 400, MUTED)
        s.add(f'<rect x="{x0}" y="{y + 22}" width="{ours * scale:.1f}" height="18" rx="3" fill="{INK}"/>')
        s.text(x0 + ours * scale + 8, y + 36, f"{ours:.1f}", 13, 700, INK)
    s.text(36, s.h - 20, "363 rows from 13 unseen medicines. Per-language numbers, 95% intervals and McNemar tests: eval/PAIRED_STATS.md",
           12, 400, MUTED)
    s.save("results.svg")


if __name__ == "__main__":
    pipeline()
    evaluation()
    phone_app()
    results()
    print("wrote", ", ".join(sorted(p.name for p in OUT.glob("*.svg"))))
