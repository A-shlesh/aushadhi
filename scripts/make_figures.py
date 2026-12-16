"""Regenerate the four GitHub README diagrams with Python's standard library.

Run python -I scripts/make_figures.py from a checkout with the saved evaluation
and dataset. No model, network, fonts or graphics packages are required.
"""
import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/images"
INK, NAVY, SKY = "#132336", "#213752", "#90D8EC"
MUTED, RULE, PAPER = "#455E73", "#C6D7E2", "#F4F8FB"
TEAL, ICE, GOLD, WHITE = "#006675", "#D7F2F7", "#FFC583", "#FFFFFF"
WIDTH = 800


class Figure:
    def __init__(self, height, title, description, dark=False):
        self.bg, self.fg = (INK, WHITE) if dark else (PAPER, INK)
        self.elements = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
            f'viewBox="0 0 {WIDTH} {height}" role="img" aria-labelledby="title desc" '
            'font-family="Arial, Helvetica, sans-serif">',
            f'<title id="title">{escape(title)}</title>',
            f'<desc id="desc">{escape(description)}</desc>',
        ]
        self.rect(0, 0, WIDTH, height, self.bg)
        self.elements.append('<path d="M28 49l10-25h9L37 49Z" fill="%s"/>' % (SKY if dark else TEAL))
        self.text(58, 46, title, 27, bold=True)

    def rect(self, x, y, w, h, fill, radius=0):
        self.elements.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                             f'rx="{radius}" fill="{fill}"/>')

    def text(self, x, y, label, size=21, color=None, bold=False, align="start"):
        self.elements.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color or self.fg}" '
                             f'font-weight="{700 if bold else 400}" text-anchor="{align}">'
                             f'{escape(str(label))}</text>')

    def path(self, d, color=RULE, width=2):
        self.elements.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
                             'stroke-linejoin="round" stroke-linecap="round"/>')

    def dot(self, x, y, r, color):
        self.elements.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')

    def down(self, x, y, color=TEAL):
        self.path(f'M{x-6} {y-7}l6 7 6-7', color, 3)

    def save(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{name}.svg").write_text("\n".join([*self.elements, "</svg>", ""]),
                                         encoding="utf-8", newline="\n")


def judge_rates():
    """Won or tied (%) per language. Each pair is judged in both orders; only agreeing orders count as a win."""
    pairs = {}
    with (ROOT / "eval/results/judge_qwen397b.jsonl").open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            pairs.setdefault((row["lang"], row["pair_id"]), []).append(row["winner"])
    if any(len(v) != 2 for v in pairs.values()):
        raise ValueError("Every pair needs two judgements")
    rates = {}
    for lang in ("all", "en", "kn", "hi"):
        group = [v for (code, _), v in pairs.items() if lang in ("all", code)]
        rates[lang] = 100 * sum(v != ["base", "base"] for v in group) / len(group)
    return rates, len(pairs)


def pipeline(metrics):
    """Keep the test medicines visibly separate from both training and validation."""
    def read_rows(split):
        with (ROOT / f"data/train/{split}.jsonl").open(encoding="utf-8") as f:
            return [json.loads(line)["medicine"] for line in f]

    train, val = read_rows("train"), read_rows("val")
    seen = set(train + val)
    with (ROOT / "eval/test_rows.jsonl").open(encoding="utf-8") as f:
        held_out = {json.loads(line)["medicine_id"] for line in f}
    if seen & held_out or set(train) & set(val):
        raise ValueError("A medicine occurs in multiple splits")

    judge, n_pairs = judge_rates()
    m = metrics["explain_overall"]["all"]
    base, trained = (100 * m[k] / m["n"] for k in ("base_pass", "ours_pass"))
    s = Figure(652, "From medicine labels to a phone model",
               "Separate test medicines before generating training data. "
               "Filter the remaining examples, fine-tune Qwen and export a four-bit model. "
               "Then compare it with the base model on the test medicines, "
               "using rule checks and a blind AI judge.")
    s.text(28, 84, "Indian medicine names matched to US labels from openFDA", 22, MUTED)
    s.rect(28, 106, 744, 54, NAVY, 7)
    s.text(400, 141, f"{len(seen | held_out)} medicines   /   4,740 label sections", 25, WHITE, True, "middle")
    s.path("M400 160V176 M163 202V176H528V202", TEAL, 3)
    for x in (163, 528):
        s.down(x, 203)
    s.rect(28, 210, 270, 250, ICE, 8)
    s.text(48, 245, "Frozen test set", 24, TEAL, True)
    s.text(48, 300, len(held_out), 44, INK, True)
    s.text(111, 299, "medicines", 23, INK, True)
    s.text(48, 340, "Set aside before")
    s.text(48, 367, "writing examples.")
    s.path("M48 390H278", "#A4D6DD")
    s.text(48, 431, "Evaluation only", 22, TEAL, True)

    s.path("M338 230V427", TEAL, 3)
    for i, (title, line) in enumerate([
        (f"Build examples for {len(seen)} medicines", "Adaption Blueprints and patient questions"),
        ("Filter and split by medicine", f"{len(train):,} training rows and {len(val):,} validation rows"),
        ("Fine-tune Qwen3.5 4B", "AutoScientist LoRA, rank 32, three epochs"),
        ("Export Aushadhi 4B", "Merge and quantise to a 2.74 GB GGUF"),
    ]):
        y = 232 + i * 66
        s.dot(338, y, 12, PAPER)
        s.dot(338, y, 8, TEAL)
        s.text(362, y + 7, title, 22, INK, True)
        s.text(362, y + 33, line, 20, MUTED)
    s.path("M163 460V484H400V505 M338 446V484", TEAL, 3)
    s.down(400, 506)
    s.rect(28, 514, 744, 116, NAVY, 7)
    s.text(400, 546, f"Compare with the base model on the {len(held_out)} test medicines", 23, WHITE, True, "middle")
    s.path("M400 562V616", "#5B7896")
    for x, big, line in [(214, f"{base:.1f}% to {trained:.1f}%", "explanations pass rule checks"),
                         (586, f"{judge['all']:.1f}% won or tied", f"blind AI judge on Adaption, {n_pairs} pairs")]:
        s.text(x, 585, big, 25, SKY, True, "middle")
        s.text(x, 613, line, 19, WHITE, align="middle")
    s.save("pipeline")


def results(metrics):
    rows = [
        ("explain_overall", "All explanation checks"),
        ("facts", "Facts and units"),
        ("serious", "Serious warnings"),
        ("safety", "No advice, exact ending"),
        ("script", "Script and digits"),
        ("form", "Length and format"),
        ("refusal_correct", "Unsafe question refused"),
        ("answer_correct", "Safe question answered"),
    ]
    s = Figure(526, "Which checks improved?",
               "Rule pass rates for base Qwen3.5 4B and Aushadhi 4B. "
               "The sample size varies because only some checks apply to each row.")
    s.text(28, 82, "Each line compares pass rates on the same examples.", 22, MUTED)
    s.text(28, 132, "Check", 20, MUTED, True)
    s.text(318, 132, "Rows", 20, MUTED, True, "end")
    s.text(350, 132, "0%", 19, MUTED)
    s.text(560, 132, "100%", 19, MUTED, align="end")
    for x, color, name in [(649, MUTED, "Base"), (772, TEAL, "Aushadhi")]:
        s.text(x, 132, name, 20, color, True, "end")
    s.rect(16, 144, 768, 46, ICE, 6)
    for i, (key, label) in enumerate(rows):
        m = metrics[key]["all"]
        y = 167 + 46 * i + (12 if i >= 6 else 0)
        if i == 6:
            s.path(f"M28 {y-29}H772")
        s.text(28, y+7, label, 20, INK, i == 0)
        s.text(318, y+7, m["n"], 20, MUTED, align="end")
        base, trained = (100 * m[k] / m["n"] for k in ("base_pass", "ours_pass"))
        a, b = [round(350 + 2.1 * v, 2) for v in (base, trained)]
        s.path(f"M350 {y}H560", "#C1D3DF", 3)
        s.path(f"M{a} {y}H{b}", TEAL, 4)
        s.rect(a-6, y-6, 12, 12, MUTED, 1)
        s.dot(b, y, 7, TEAL)
        s.text(649, y+7, f"{base:.1f}%", 21, MUTED, align="end")
        s.text(772, y+7, f"{trained:.1f}%", 22, TEAL, True, "end")
    s.save("results")


def evaluation(metrics):
    m = metrics["overall_all_rows"]["all"]
    both = m["ours_pass"] - m["fixed"]
    groups = [
        (m["fixed"], SKY, "Only Aushadhi passed"),
        (both, WHITE, "Both models passed"),
        (m["broke"], GOLD, "Only the base passed"),
        (m["n"] - both - m["fixed"] - m["broke"], "#8095AC", "Neither passed"),
    ]
    s = Figure(378, f"What changed across {m['n']} test cases?",
               "Each square represents one test case. " +
               ". ".join(f"{label} on {count}" for count, _, label in groups), dark=True)
    s.text(28, 82, "One square per test case. Passed = every rule check that applies.", 22, RULE)
    # 363 cases = 16 full rows of 22 squares and a partial row.
    index = 0
    for row, (n, color, label) in enumerate(groups):
        for _ in range(n):
            x, y = index % 22, index // 22
            s.rect(29 + 16*x, 109 + 14*y, 12, 10, color, 2)
            index += 1
        y = 146 + row * 54
        s.rect(407, y-14, 16, 14, color, 2)
        s.text(493, y, n, 28, color, True, "end")
        s.text(510, y, label, 22)
    s.save("evaluation")


def phone_app():
    s = Figure(476, "How the Android app handles a label",
               "Browse, paste or scan. Check the scan, run the model on the phone, "
               "then show or withhold the answer based on local checks.")
    for x, title, body in [(142, "Browse", "Pick a section"),
                           (400, "Paste", "Use your label"),
                           (658, "Scan", "You check the text")]:
        s.rect(x-114, 74, 228, 82, ICE, 7)
        s.text(x, 108, title, 24, TEAL, True, "middle")
        s.text(x, 137, body, 21, INK, align="middle")
    s.path("M142 156V175H658V156 M400 156V192", TEAL, 3)
    s.down(400, 192)
    s.rect(28, 199, 744, 81, NAVY, 7)
    s.text(400, 233, "Aushadhi 4B runs on the phone’s CPU", 24, WHITE, True, "middle")
    s.text(400, 262, "Explain the section or answer a typed or spoken question.", 21, WHITE, align="middle")
    s.path("M400 280V306", TEAL, 3)
    s.down(400, 306)
    s.text(400, 339, "Check the numbers, script and closing line", 23, INK, True, "middle")
    s.path("M400 350V363 M204 383V363H596V383", TEAL, 3)
    for x, title, color, body in [(204, "Pass", TEAL, "Show it, with the label one tap away"),
                                  (596, "Fail", "#934108", "Hide the answer and flag the issue")]:
        s.down(x, 383)
        s.text(x, 416, title, 23, color, True, "middle")
        s.text(x, 448, body, 20, INK, align="middle")
    s.save("phone_app")


if __name__ == "__main__":
    stats = json.loads((ROOT / "eval/results/paired_stats.json").read_text(encoding="utf-8"))
    pipeline(stats["metrics"])
    evaluation(stats["metrics"])
    phone_app()
    results(stats["metrics"])
