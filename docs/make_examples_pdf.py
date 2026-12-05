"""Builds docs/Farm_Alert_Examples.pdf: 5 real Stress, Watch and Normal examples with their full result.

    python docs/take_example_shots.py     (first: runs the examples on the website)
    python docs/make_examples_pdf.py      (needs reportlab)
"""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

DOCS = Path(__file__).parent
EX = DOCS / "examples"
OUT = DOCS / "Farm_Alert_Examples.pdf"

GREEN, LIGHT, GREY = colors.HexColor("#2F5233"), colors.HexColor("#F1F4EF"), colors.HexColor("#52514e")
LEVEL_COLOR = {"stress": colors.HexColor("#A8432F"), "watch": colors.HexColor("#C8811A"),
               "normal": colors.HexColor("#3B6B40")}
LEVEL_TITLE = {"stress": "Stress", "watch": "Watch", "normal": "Normal"}
LEVEL_MEANING = {
    "stress": "The model expects next month's greenness to be <b>far below</b> the normal for this place and month "
              "(z below -0.6). The farmer should act now.",
    "watch": "The model expects next month's greenness to be <b>somewhat below</b> normal (z between -0.6 and -0.2). "
             "The farmer should keep a close eye and prepare.",
    "normal": "The model expects next month's greenness to be <b>around or above</b> normal (z -0.2 or higher). "
              "No special action is needed.",
}

ss = getSampleStyleSheet()
P = ParagraphStyle("P", parent=ss["BodyText"], fontSize=9.5, leading=13, spaceAfter=4)
SMALL = ParagraphStyle("S", parent=P, fontSize=8.5, leading=11.5, textColor=GREY)
H1 = ParagraphStyle("H1", parent=ss["Title"], fontSize=24, leading=29, textColor=GREEN, alignment=0)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=15, leading=19, textColor=GREEN, spaceBefore=4)
H3 = ParagraphStyle("H3", parent=ss["Heading3"], fontSize=10.5, leading=13, textColor=GREEN,
                    spaceBefore=6, spaceAfter=2)
CELL = ParagraphStyle("C", parent=P, fontSize=8.5, leading=10.5, spaceAfter=0)
CELLW = ParagraphStyle("CW", parent=CELL, fontName="Helvetica-Bold", textColor=colors.white)


def esc(t) -> str:
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("→", "->")


def month_name(ym: str) -> str:
    import calendar
    y, m = ym.split("-")
    return f"{calendar.month_abbr[int(m)]} {y}"


def level_chip(level: str) -> Table:
    t = Table([[Paragraph(LEVEL_TITLE[level].upper(), CELLW)]], colWidths=[2.1 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LEVEL_COLOR[level]),
                           ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("TOPPADDING", (0, 0), (-1, -1), 3),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


def grid(rows, widths, head_color=GREEN, zebra=True):
    t = Table(rows, colWidths=widths, repeatRows=1)
    style = [("BACKGROUND", (0, 0), (-1, 0), head_color), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d5dad0")),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if zebra:
        style += [("BACKGROUND", (0, i), (-1, i), LIGHT) for i in range(2, len(rows), 2)]
    t.setStyle(TableStyle(style))
    return t


def example_page(n: int, ex: dict) -> list:
    r = ex["response"]
    f, rec, sim = r["forecast"], r["recommendation"], r["similar_seasons"]
    lvl = f["level"]
    left = []
    left.append(Paragraph("What you type on <b>Check my farm</b>", H3))
    left.append(grid([[Paragraph(h, CELLW) for h in ("Latitude", "Longitude", "Crop", "Irrigated")],
                      [Paragraph(str(ex["lat"]), CELL), Paragraph(str(ex["lon"]), CELL),
                       Paragraph(ex["crop"], CELL), Paragraph("yes" if ex["irrigated"] else "no", CELL)]],
                     [2.0 * cm, 2.1 * cm, 2.2 * cm, 1.8 * cm]))
    left.append(Paragraph("Result", H3))
    left.append(grid([[Paragraph(h, CELLW) for h in ("Level", "Forecast", "Normal", "z")],
                      [Paragraph(f"<b>{LEVEL_TITLE[lvl]}</b>", CELL), Paragraph(f"{f['ndvi_pred']:.2f}", CELL),
                       Paragraph(f"{f['ndvi_normal']:.2f}", CELL), Paragraph(f"{f['z_score']:.2f}", CELL)]],
                     [2.0 * cm, 2.1 * cm, 2.2 * cm, 1.8 * cm], head_color=LEVEL_COLOR[lvl]))
    left.append(Spacer(1, 3))
    left.append(Paragraph(f"<i>{esc(rec['summary'])}</i>", P))
    left.append(Paragraph("Why (reasons from the model)", H3))
    for d in f["drivers"]:
        arrow = "<font color='#A8432F'>&#9660; toward stress</font>" if d["direction"] == "negative" \
            else "<font color='#3B6B40'>&#9650; toward normal</font>"
        left.append(Paragraph(f"<b>{esc(d['label'])}: {esc(d['value_text'])}</b> ({esc(d['normal_text'])}) "
                              f"- {arrow}, {esc(d['strength_text'])}", P))
    extra = [w for w in rec["why"] if not any(w.startswith(d["label"]) for d in f["drivers"])]
    for w in extra:
        left.append(Paragraph(f"&bull; {esc(w)}", P))
    left.append(Paragraph("Evidence (similar past seasons)", H3))
    left.append(Paragraph(esc(rec["evidence"]), P))
    left.append(Paragraph(", ".join(f"{month_name(i['month'])} -> {i['next_level']}" for i in sim["items"]), SMALL))
    left.append(Paragraph("Recommended actions", H3))
    for i, a in enumerate(rec["actions"], 1):
        left.append(Paragraph(f"{i}. {esc(a['action'])} <font color='#52514e' size='8'>({esc(a['reason'])})</font>", P))
    left.append(Paragraph(f"Confidence: <b>{esc(rec['confidence']).capitalize()}</b>", P))

    img = Image(str(EX / f"{ex['point_id']}.png"))
    scale = min(8.4 * cm / img.imageWidth, 22 * cm / img.imageHeight)
    img.drawWidth, img.drawHeight = img.imageWidth * scale, img.imageHeight * scale
    body = Table([[left, img]], colWidths=[9.0 * cm, 8.5 * cm])
    body.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (0, 0), 10)]))
    head = Table([[level_chip(lvl), Paragraph(f"{LEVEL_TITLE[lvl]} example {n} - {esc(ex['place'])} "
                                              f"({ex['point_id']})", H2)]], colWidths=[2.5 * cm, 15 * cm])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return [head, Spacer(1, 6), body, PageBreak()]


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GREY)
    canvas.drawString(1.8 * cm, 1.1 * cm, "Farm Alert - demo examples")
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"page {doc.page}")
    canvas.restoreState()


def main():
    data = json.loads((EX / "examples.json").read_text(encoding="utf-8"))
    month = month_name(data[0]["response"]["forecast"]["target_month"])
    story = [Paragraph("Farm Alert - Demo examples", H1),
             Paragraph(f"5 real examples for each level (Stress, Watch, Normal), forecast for <b>{month}</b>. "
                       "Every result below was produced by the running website; the picture on each page is a "
                       "screenshot of what the farmer sees.", P),
             Paragraph("How to show an example in the presentation", H3),
             Paragraph("1. Log in. &nbsp;2. Open <b>Check my farm</b>. &nbsp;3. <b>Type</b> the latitude and longitude "
                       "in the boxes (do not click the map, so you land exactly on the monitored point). "
                       "&nbsp;4. Pick the crop and Irrigated yes/no. &nbsp;5. Press <b>Analyze</b>.", P),
             Paragraph("What the levels mean", H3)]
    for lvl in ("stress", "watch", "normal"):
        row = Table([[level_chip(lvl), Paragraph(LEVEL_MEANING[lvl], P)]], colWidths=[2.5 * cm, 15 * cm])
        row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        story += [row, Spacer(1, 3)]
    story.append(Paragraph("<b>Forecast</b> = predicted greenness (NDVI) next month. <b>Normal</b> = the usual "
                           "greenness of this place in that month (2005-2020 average). <b>z</b> = how far the "
                           "forecast is from normal, in units of the usual year-to-year variation.", SMALL))
    story.append(Paragraph("All 15 examples", H3))
    rows = [[Paragraph(h, CELLW) for h in ("#", "Level", "Place (point)", "Latitude", "Longitude", "Crop",
                                            "Irr.", "Forecast", "Normal", "z")]]
    count = {}
    for ex in data:
        f = ex["response"]["forecast"]
        count[f["level"]] = count.get(f["level"], 0) + 1
        rows.append([Paragraph(str(count[f["level"]]), CELL),
                     Paragraph(f"<font color='{LEVEL_COLOR[f['level']].hexval().replace('0x', '#')}'><b>"
                               f"{LEVEL_TITLE[f['level']]}</b></font>", CELL),
                     Paragraph(f"{esc(ex['place'])} ({ex['point_id']})", CELL),
                     Paragraph(str(ex["lat"]), CELL), Paragraph(str(ex["lon"]), CELL),
                     Paragraph(ex["crop"], CELL), Paragraph("yes" if ex["irrigated"] else "no", CELL),
                     Paragraph(f"{f['ndvi_pred']:.2f}", CELL), Paragraph(f"{f['ndvi_normal']:.2f}", CELL),
                     Paragraph(f"{f['z_score']:.2f}", CELL)])
    story.append(grid(rows, [0.55 * cm, 1.6 * cm, 3.2 * cm, 1.75 * cm, 1.95 * cm, 1.9 * cm, 1.05 * cm, 1.85 * cm,
                             1.5 * cm, 1.15 * cm]))
    story.append(Spacer(1, 6))
    story.append(Paragraph("The advice in these examples comes from the rule-based crop guidance (no OpenAI key "
                           "was set). With a key, the AI writes the advice from the same facts; the level, numbers, "
                           "reasons and evidence stay exactly the same.", SMALL))
    story.append(PageBreak())

    count = {}
    for ex in data:
        lvl = ex["response"]["forecast"]["level"]
        count[lvl] = count.get(lvl, 0) + 1
        story += example_page(count[lvl], ex)
    story.pop()   # no empty page at the end

    SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.5 * cm,
                      bottomMargin=1.6 * cm, title="Farm Alert - Demo examples",
                      author="Farm Alert").build(story, onFirstPage=on_page, onLaterPages=on_page)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
