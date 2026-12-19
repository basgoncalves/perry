"""Make the "paper under review" part of the demo in Perry Online: ../opensci-review/

    pip install reportlab pymupdf pillow
    python tools/make_demo_review.py

Writes a two-page short communication (paper.pdf, invented data), a picture of each page, and
review.json: the reviewers' comments with the place on the page each one is about. A comment is tied
to the text by its `quote`, which must appear word for word in the paper.
"""
import io
import json
import os
import re

import pymupdf
from PIL import Image
from reportlab.graphics import renderSVG
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (BaseDocTemplate, Frame, FrameBreak, KeepTogether, NextPageTemplate, PageTemplate, Paragraph, Spacer,
                                Table, TableStyle)

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "opensci-review")
TITLE = "Ten minutes of calf warm-up increases ankle motion during walking: a short communication"
NAVY = HexColor("#14213d")

body = ParagraphStyle("body", fontName="Times-Roman", fontSize=12.5, leading=17.5, alignment=TA_JUSTIFY, spaceAfter=9)
h = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=NAVY, spaceBefore=9, spaceAfter=5)
small = ParagraphStyle("small", parent=body, fontSize=10.5, leading=14)
title = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=NAVY, spaceAfter=7)
by = ParagraphStyle("by", fontName="Helvetica", fontSize=9.5, leading=13, textColor=HexColor("#475467"))
cell = ParagraphStyle("cell", fontName="Times-Roman", fontSize=10, leading=12.5)


BLOCKS = []     # the same paper as plain text, for the demo's "Edits" and "Final" views
TABLE = [["Outcome", "Before", "After", "p"],
         ["Ankle range of motion (°)", "27.1 (3.2)", "29.0 (3.4)", "0.002"],
         ["Walking speed (m/s)", "1.32 (0.14)", "1.33 (0.15)", "0.38"],
         ["Step length (m)", "0.69 (0.05)", "0.70 (0.05)", "0.15"]]


def P(text, style):
    """A paragraph of the PDF; also noted in BLOCKS."""
    if style is not cell:
        lead = re.match(r"<b>([^<]+)</b> ", text)
        plain = re.sub(r"<[^>]+>", "", re.sub(r"<br/>", "\n", re.sub(r"<super>(\d)</super> ?", r" [\1] ", text))).strip()
        if plain.startswith("Figure 1."):
            BLOCKS.append({"kind": "figure"})
        BLOCKS.append({"kind": style.name, "text": re.sub(r" +", " ", plain), "lead": lead.group(1) if lead and style is not by else ""})
        if plain.startswith("Table 1."):
            BLOCKS.append({"kind": "table", "rows": TABLE})
    return Paragraph(text, style)


def figure():
    d = Drawing(236, 142)
    base, scale = 24, 3.2
    d.add(Line(30, base, 226, base, strokeColor=NAVY))
    d.add(Line(30, base, 30, 136, strokeColor=NAVY))
    for v in (0, 10, 20, 30):
        d.add(String(25, base + v * scale - 3, str(v), fontName="Helvetica", fontSize=8, textAnchor="end"))
    for x, mean, sd, label, col in ((62, 27.1, 3.2, "Before", "#98a2b3"), (142, 29.0, 3.4, "After", "#2563eb")):
        d.add(Rect(x, base, 48, mean * scale, fillColor=HexColor(col), strokeColor=None))
        top, c = base + mean * scale, x + 24
        d.add(Line(c, top - sd * scale, c, top + sd * scale, strokeWidth=1.2))
        d.add(Line(c - 5, top + sd * scale, c + 5, top + sd * scale, strokeWidth=1.2))
        d.add(Line(c - 5, top - sd * scale, c + 5, top - sd * scale, strokeWidth=1.2))
        d.add(String(c, 12, label, fontName="Helvetica", fontSize=9, textAnchor="middle"))
    return d


def story():
    table = Table([[P(c, cell) for c in r] for r in TABLE], colWidths=[84, 56, 56, 40])
    table.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, NAVY), ("LINEBELOW", (0, 0), (-1, 0), .6, NAVY),
                               ("LINEBELOW", (0, -1), (-1, -1), 1, NAVY), ("LEFTPADDING", (0, 0), (-1, -1), 2),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 2), ("TOPPADDING", (0, 0), (-1, -1), 3)]))
    return [
        P(TITLE, title), P("<b>Alice Author</b><super>1</super> and <b>Bob Author</b><super>2</super>", by),
        P("<super>1</super> Griffith University. <super>2</super> Demo University. Corresponding author: alice@opensci.local", by),
        NextPageTemplate("later"), FrameBreak(),
        P("Abstract", h),
        P("Stiff calf muscles can limit how far the ankle moves in walking. We tested whether a ten-minute calf warm-up "
          "changes ankle motion in healthy adults. Twenty adults walked on a level walkway before and after the warm-up "
          "while a camera system tracked their legs. Ankle range of motion rose by 1.9 degrees (95% confidence interval "
          "0.8 to 3.0). Walking speed and step length did not change. A short calf warm-up improves walking in healthy "
          "adults.", body),
        P("<b>Keywords:</b> ankle, gait, warm-up, calf", small),
        P("1. Introduction", h),
        P("The ankle does much of the work that pushes the body forward in walking. When the calf is stiff, the shin "
          "cannot move as far over the foot, and the ankle range of motion becomes smaller.", body),
        P("Warm-up exercises are cheap, quick and need no equipment. They are common before sport, but less is known "
          "about their effect on everyday walking. We therefore asked one simple question: does ten minutes of calf "
          "warm-up change how far the ankle moves during walking? We expected a small increase.", body),
        P("2. Methods", h),
        P("<b>Participants.</b> Twenty healthy adults took part (10 women, 10 men; mean age 29 years). None had a leg "
          "injury in the past six months. All gave written consent.", body),
        P("<b>Protocol.</b> Each person walked ten times along a 10 m walkway at a comfortable speed. They then did the "
          "warm-up and walked ten more times. The warm-up had two parts: five minutes of calf stretching and five "
          "minutes of slow heel raises.", body),
        P("<b>Measurement.</b> Eight cameras recorded reflective markers on the foot and shin at 100 Hz. Marker "
          "positions were smoothed with a low-pass filter. Ankle range of motion was the largest minus the smallest "
          "ankle angle in each stride, averaged over all strides.", body),
        P("<b>Statistics.</b> We compared values before and after the warm-up with paired t-tests. The significance "
          "level was 0.05.", body),
        P("3. Results", h),
        P("All twenty people finished the study. Ankle range of motion was 27.1 degrees before and 29.0 degrees after "
          "the warm-up, a mean increase of 1.9 degrees (p = 0.002; Figure 1). Walking speed and step length stayed "
          "about the same (Table 1).", body),
        figure(), Spacer(1, 4),
        P("<b>Figure 1.</b> Ankle range of motion (degrees) before and after the warm-up. Bars show the group mean.", small),
        Spacer(1, 6),
        KeepTogether([P("<b>Table 1.</b> Mean (standard deviation) of each outcome, 20 people.", small), table, Spacer(1, 8)]),
        P("4. Discussion", h),
        P("Ten minutes of calf warm-up was followed by a small increase in ankle range of motion. Because speed and "
          "step length did not change, people seem to have walked in the same way overall, with slightly more movement "
          "at the ankle.", body),
        P("The likely reason is that stretching and heel raises make the calf less stiff for a short time. We did not "
          "measure stiffness, so this remains an idea to test. We also measured people only once, directly after the "
          "warm-up, and do not know how long the change lasts.", body),
        P("The study has a practical message: a short routine that anyone can do at home is enough to produce a "
          "measurable change in ankle motion. Whether older adults or people with stiff ankles respond in the same way "
          "is a useful next question.", body),
        FrameBreak(), P("5. Conclusion", h),
        P("A ten-minute calf warm-up increased ankle motion during walking in healthy adults. People should do this "
          "warm-up every day to prevent injury.", body),
        P("Data availability", h), P("All data and code are openly available (demo link).", small),
        P("Competing interests", h), P("The authors declare none.", small),
        P("References", h),
        P("1. Example A, Sample B (2024). Placeholder reference on ankle motion. <i>Demo Journal</i> 1:1-8.<br/>"
          "2. Sample C (2025). Placeholder reference on warm-up exercise. <i>Demo Journal</i> 2:10-15.", small),
    ]


COMMENTS = [
    ("Reviewer 1", "Major", "A short calf warm-up improves walking in healthy adults.",
     "This goes further than your results. Ankle motion increased, but speed and step length did not change. "
     "Please say what changed instead of \"improves walking\"."),
    ("Reviewer 2", "Minor", "Twenty healthy adults took part (10 women, 10 men; mean age 29 years).",
     "How did you decide on twenty people? Please add one sentence on the sample size, and give the age range."),
    ("Reviewer 2", "Major", "They then did the warm-up and walked ten more times.",
     "There is no control condition. The first ten walks could have warmed up the ankle by themselves. Could you add "
     "a group that rests for ten minutes, or discuss this as a limitation?"),
    ("Reviewer 1", "Minor", "Marker positions were smoothed with a low-pass filter.",
     "Please give the filter type and cut-off frequency, so that others can repeat the analysis."),
    ("Reviewer 1", "Minor", "Bars show the group mean.",
     "The figure also has error bars, but the caption does not say what they are. Standard deviation or confidence "
     "interval? Showing each person as a dot would help too."),
    ("Reviewer 2", "Major", "People should do this warm-up every day to prevent injury.",
     "The study did not measure injuries or daily use, so it cannot support this advice. Please remove the sentence "
     "or rewrite it as a question for future work."),
]


def page(canvas, doc):
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(HexColor("#667085"))
    canvas.drawString(48, 28, "OpenScience demo manuscript. All data are invented.")
    canvas.drawRightString(A4[0] - 48, 28, f"Page {doc.page} of 2")


def build(out, heading, author, flow):
    """Write paper.pdf and a picture of each page; return the open PDF."""
    os.makedirs(out, exist_ok=True)
    pdf = os.path.join(out, "paper.pdf")
    W, H = A4
    w = (W - 96 - 22) / 2
    pad = dict(leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    cols = lambda top: [Frame(48, 46, w, top - 46, **pad), Frame(48 + w + 22, 46, w, top - 46, **pad)]  # noqa: E731
    doc = BaseDocTemplate(pdf, pagesize=A4, title=heading, author=author + " (demo)", invariant=1)
    doc.addPageTemplates([PageTemplate("first", [Frame(48, H - 138, W - 96, 98, **pad), *cols(H - 146)], onPage=page),
                          PageTemplate("later", cols(H - 44), onPage=page)])
    doc.build(flow)

    d = pymupdf.open(pdf)
    assert len(d) == 2, f"{len(d)} pages, wanted 2"
    for i, p in enumerate(d, 1):
        pix = p.get_pixmap(matrix=pymupdf.Matrix(3, 3))
        Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB").save(os.path.join(out, f"page{i}.webp"), quality=82, method=6)
    return d


def main():
    W, H = A4
    w = (W - 96 - 22) / 2
    d = build(OUT, TITLE, "Alice Author, Bob Author", story())

    items = []
    for n, (who, kind, quote, text) in enumerate(COMMENTS, 1):
        want = quote.split()
        hits = []
        for pno, p in enumerate(d):
            words = p.get_text("words", sort=False)
            for i in range(len(words) - len(want) + 1):
                if [x[4] for x in words[i:i + len(want)]] == want:
                    hits.append((pno, words[i:i + len(want)]))
        assert len(hits) == 1, f"comment {n}: passage found {len(hits)} times"
        pno, words = hits[0]
        lines = {}
        for x0, y0, x1, y1, _, block, line, _ in words:
            b = lines.setdefault((block, line), [x0, y0, x1, y1])
            b[0], b[1], b[2], b[3] = min(b[0], x0), min(b[1], y0), max(b[2], x1), max(b[3], y1)
        boxes = [[round(b[0] / W, 4), round(b[1] / H, 4), round((b[2] - b[0]) / W, 4), round((b[3] - b[1]) / H, 4)]
                 for b in lines.values()]
        block = [i for i, b in enumerate(BLOCKS) if quote in b.get("text", "")]
        assert len(block) == 1, f"comment {n}: in {len(block)} blocks"
        items.append({"n": n, "block": block[0], "who": who, "kind": kind, "quote": quote, "text": text, "page": pno + 1, "boxes": boxes})
    with open(os.path.join(OUT, "figure1.svg"), "w", encoding="utf-8") as fh:
        fh.write(renderSVG.drawToString(figure()))
    with open(os.path.join(OUT, "review.json"), "w", encoding="utf-8") as fh:
        json.dump({"title": TITLE, "pages": 2, "ratio": round(H / W, 5), "column": round(w / W, 4), "comments": items, "blocks": BLOCKS},
                  fh, ensure_ascii=False, indent=1)
    print("2 pages,", len(items), "comments:", ", ".join(f"{c['n']} on p{c['page']} ({len(c['boxes'])} lines)" for c in items))


if __name__ == "__main__":
    main()
