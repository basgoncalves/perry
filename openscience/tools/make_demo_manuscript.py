"""Make the manuscript that the reviewer comments on in the demo in Perry Online: ../opensci-manuscript/

    pip install reportlab pymupdf pillow
    python tools/make_demo_manuscript.py

Writes a two-page paper (paper.pdf, invented data), a picture of each page, and manuscript.json: where
every word is on the page, and which sentence and paragraph it belongs to, so a tap can select text.
"""
import json
import os
import re
import sys

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.platypus import FrameBreak, KeepTogether, NextPageTemplate, Spacer, Table, TableStyle

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import make_demo_review as base  # noqa: E402
from make_demo_review import NAVY, P, body, by, cell, h, small, title  # noqa: E402
from opensci.seed import ABSTRACT_IN_REVIEW  # noqa: E402

OUT = os.path.join(os.path.dirname(base.OUT), "opensci-manuscript")
TITLE = "Training load, not loading rate, predicts running injury"
TABLE = [["Measure", "Injured (n = 58)", "Not injured (n = 142)"],
         ["Loading rate (BW/s)", "71.9 (14.8)", "70.8 (15.1)"],
         ["Weekly distance (km)", "31 (12)", "30 (11)"],
         ["Abrupt increase", "34 (59%)", "38 (27%)"]]
EXAMPLES = [
    ("Minor", "We counted an increase of more than 30% from one week to the next as abrupt.",
     "Why 30%? Please explain the choice, or show that the result holds with another limit."),
    ("Major", "Runners should therefore avoid abrupt increases in weekly distance.",
     "The study shows a link, not a cause. Please word this advice more carefully."),
]


def figure():
    d = Drawing(236, 136)
    low, scale = 24, 1.9
    d.add(Line(30, low, 226, low, strokeColor=NAVY))
    d.add(Line(30, low, 30, 130, strokeColor=NAVY))
    for v in (0, 20, 40):
        d.add(String(25, low + v * scale - 3, str(v), fontName="Helvetica", fontSize=8, textAnchor="end"))
    for x, share, label, col in ((62, 19, "No abrupt increase", "#98a2b3"), (148, 47, "Abrupt increase", "#2563eb")):
        d.add(Rect(x, low, 48, share * scale, fillColor=HexColor(col), strokeColor=None))
        d.add(String(x + 24, low + share * scale + 4, f"{share}%", fontName="Helvetica", fontSize=9, textAnchor="middle"))
        d.add(String(x + 24, 12, label, fontName="Helvetica", fontSize=8, textAnchor="middle"))
    return d


def story():
    table = Table([[P(c, cell) for c in r] for r in TABLE], colWidths=[92, 68, 76])
    table.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, NAVY), ("LINEBELOW", (0, 0), (-1, 0), .6, NAVY),
                               ("LINEBELOW", (0, -1), (-1, -1), 1, NAVY), ("LEFTPADDING", (0, 0), (-1, -1), 2),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 2), ("TOPPADDING", (0, 0), (-1, -1), 3)]))
    return [
        P(TITLE, title), P("<b>Alice Author</b>", by), P("Griffith University. Corresponding author: alice@opensci.local", by),
        NextPageTemplate("later"), FrameBreak(),
        P("Abstract", h), P(ABSTRACT_IN_REVIEW, body),
        P("<b>Keywords:</b> running, injury, gait, ground reaction forces", small),
        P("1. Introduction", h),
        P("Running is cheap, healthy and popular, but many runners get injured. Two explanations are common. One blames "
          "how hard the foot hits the ground, often measured as the vertical loading rate. The other blames how much, "
          "and how suddenly, people train.", body),
        P("Few studies have looked at both in the same runners. We asked which of the two is linked to injury over one "
          "season.", body),
        P("2. Methods", h),
        P("<b>Participants.</b> Two hundred recreational runners took part (96 women, 104 men; mean age 36 years). All "
          "were free of injury at the start.", body),
        P("<b>Gait test.</b> At baseline each runner ran for five minutes on an instrumented treadmill at a comfortable "
          "speed. We calculated the vertical loading rate from the ground reaction force, in body weights per second "
          "(BW/s).", body),
        P("<b>Training and injury.</b> Runners logged their distance and any injury every week for six months. We "
          "counted an increase of more than 30% from one week to the next as abrupt. An injury was any pain that "
          "stopped running for at least one week.", body),
        P("<b>Statistics.</b> We used logistic regression with injury as the outcome, and loading rate and abrupt "
          "increase as predictors.", body),
        P("3. Results", h),
        P("Fifty-eight runners (29%) were injured. Loading rate was similar in injured and uninjured runners (Table 1) "
          "and did not predict injury (odds ratio 1.05 per 10 BW/s, 95% confidence interval 0.85 to 1.30).", body),
        P("Of the 72 runners with an abrupt increase, 34 were injured (47%), compared with 24 of the other 128 (19%; "
          "Figure 1). The odds ratio was 3.8 (95% confidence interval 2.0 to 7.2).", body),
        KeepTogether([figure(), Spacer(1, 4),
                      P("<b>Figure 1.</b> Share of runners injured, without and with an abrupt increase in weekly distance.", small)]),
        Spacer(1, 6),
        KeepTogether([P("<b>Table 1.</b> Mean (standard deviation) or number (percent) in each group.", small), table, Spacer(1, 8)]),
        P("4. Discussion", h),
        P("Runners who suddenly ran much more were injured more often. How hard they hit the ground made no clear "
          "difference. Training load therefore seems a better target for prevention than loading rate.", body),
        P("The study has limits. Runners reported their own distance and injuries, and gait was measured only once, at "
          "the start. Loading rate may also have changed during the season.", body),
        FrameBreak(), P("5. Conclusion", h),
        P("Abrupt increases in weekly distance were linked to running injury, and loading rate was not. Runners should "
          "therefore avoid abrupt increases in weekly distance.", body),
        P("Data availability", h), P("All data and code are on Zenodo (demo link).", small),
        P("References", h), P("1. Doe J (2024) An example reference. <i>J Open Sci</i> 1:1.", small),
    ]


def sentences(text):
    """Split into sentences; a short label such as \"Figure 1.\" stays with the sentence after it."""
    out = []
    for part in re.split(r"(?<=[.?!])\s+(?=[A-Z])", text):
        if out and len(out[-1].split()) < 4:
            out[-1] += " " + part
        else:
            out.append(part)
    return out


def main():
    base.BLOCKS.clear()
    flow = story()
    W, H = A4
    d = base.build(OUT, TITLE, "Alice Author", flow)
    stream = [(pno, *w[:5]) for pno, p in enumerate(d) for w in p.get_text("words", sort=False) if w[3] < H - 40]
    words, sent, at, skipped = [], 0, 0, []
    box = lambda x0, y0, x1, y1: [round(x0 / W, 4), round(y0 / H, 4), round((x1 - x0) / W, 4), round((y1 - y0) / H, 4)]  # noqa: E731

    def picture(label, pad):
        """The words passed over since the last paragraph belong to a figure or table: one thing to select."""
        nonlocal sent
        pno = skipped[0][0]
        left = 48 if skipped[0][1] < W / 2 else W / 2 + 11
        words.append([label, pno + 1, *box(left, min(s[2] for s in skipped) - pad, left + (W - 118) / 2,
                                           max(s[4] for s in skipped) + 4), sent, -1 - sent])
        sent += 1

    for n, b in enumerate(base.BLOCKS):
        if b["kind"] in ("by", "figure", "table"):
            continue
        skipped = []
        first = b["text"].split()[0:3]
        while [s[5] for s in stream[at:at + len(first)]] != first:
            skipped.append(stream[at])
            at += 1
        if skipped and b["text"].startswith("Figure 1."):
            picture("[Figure 1]", 8)
        elif skipped and b["text"].startswith("4. Discussion"):
            picture("[Table 1]", 4)
        for s in sentences(b["text"]):
            for w in s.split():
                pno, x0, y0, x1, y1, t = stream[at]
                assert t == w, (t, w)
                words.append([t, pno + 1, *box(x0, y0, x1, y1), sent, n])
                at += 1
            sent += 1
    text = " ".join(w[0] for w in words)
    for _, quote, _ in EXAMPLES:
        assert text.count(quote) == 1, quote
    with open(os.path.join(OUT, "manuscript.json"), "w", encoding="utf-8") as fh:
        json.dump({"title": TITLE, "pages": 2, "ratio": round(H / W, 5), "column": round((W - 118) / 2 / W, 4),
                   "examples": EXAMPLES, "words": words}, fh, ensure_ascii=False, separators=(",", ":"))
    print("2 pages,", len(words), "words,", sent, "sentences;", [w for w in words if w[0].startswith("[")])


if __name__ == "__main__":
    main()
