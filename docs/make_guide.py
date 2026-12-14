"""Builds docs/Farm_Alert_Explained.pdf, a beginner's guide to the whole project.

    pip install reportlab pillow
    python docs/take_screenshots.py     # optional: refresh docs/screenshots/ (servers must run)
    python docs/make_guide.py
"""
from pathlib import Path

from PIL import Image as PILImage
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
SHOTS = DOCS / "screenshots"
OUT = DOCS / "Farm_Alert_Explained.pdf"

GREEN = colors.HexColor("#2F5233")
LIGHT = colors.HexColor("#F1F4EF")
GREY = colors.HexColor("#52514e")
W = A4[0] - 4 * cm

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], textColor=GREEN, fontSize=20, spaceAfter=10, spaceBefore=4)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], textColor=GREEN, fontSize=14, spaceBefore=12, spaceAfter=6)
H3 = ParagraphStyle("H3", parent=ss["Heading3"], fontSize=11.5, spaceBefore=8, spaceAfter=4)
P = ParagraphStyle("P", parent=ss["BodyText"], fontSize=10.5, leading=15, spaceAfter=6)
SMALL = ParagraphStyle("S", parent=P, fontSize=9, leading=12, textColor=GREY)
BUL = ParagraphStyle("B", parent=P, leftIndent=14, bulletIndent=4, spaceAfter=3)
BOX = ParagraphStyle("BOX", parent=P, backColor=LIGHT, borderColor=GREEN, borderWidth=0.8, borderPadding=8,
                     spaceBefore=8, spaceAfter=12)
CELL = ParagraphStyle("C", parent=P, fontSize=9.5, leading=12.5, spaceAfter=0)
HEAD = ParagraphStyle("CH", parent=CELL, fontName="Helvetica-Bold", textColor=colors.white)
TITLE = ParagraphStyle("T", parent=H1, fontSize=30, leading=36, alignment=TA_CENTER)
SUB = ParagraphStyle("ST", parent=P, fontSize=13, alignment=TA_CENTER, textColor=GREY)

story = []
add = story.append


def p(text, style=P):
    add(Paragraph(text, style))


def bullets(items):
    for it in items:
        add(Paragraph(it, BUL, bulletText="•"))


def box(text):
    add(Paragraph(text, BOX))


def table(rows, widths):
    data = [[Paragraph(str(c), HEAD) for c in rows[0]]] + [[Paragraph(str(c), CELL) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d4d8d0")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("BACKGROUND", (0, 0), (-1, 0), GREEN), ("TOPPADDING", (0, 0), (-1, -1), 4),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    st += [("BACKGROUND", (0, i), (-1, i), LIGHT) for i in range(2, len(rows), 2)]
    t.setStyle(TableStyle(st))
    add(t)
    add(Spacer(1, 8))


def img(path, width=W, max_h=None, crop=None):
    path = Path(path)
    if crop:
        out = SHOTS / f"_crop_{path.stem}.png"
        PILImage.open(path).crop(crop).save(out)
        path = out
    w, h = PILImage.open(path).size
    height = width * h / w
    if max_h and height > max_h:
        width, height = max_h * w / h, max_h
    add(Image(str(path), width=width, height=height))


def flow(boxes, height=72, font=8.5):
    n, gap = len(boxes), 18
    bw = (W - gap * (n - 1)) / n
    d = Drawing(W, height)
    for i, (title, sub) in enumerate(boxes):
        x = i * (bw + gap)
        d.add(Rect(x, 6, bw, height - 12, rx=6, ry=6, fillColor=LIGHT, strokeColor=GREEN, strokeWidth=1))
        d.add(String(x + bw / 2, height / 2 + 6, title, textAnchor="middle", fontName="Helvetica-Bold", fontSize=font))
        for k, line in enumerate(sub.split("\n")):
            d.add(String(x + bw / 2, height / 2 - 7 - k * 10, line, textAnchor="middle", fontName="Helvetica",
                         fontSize=font - 1.5, fillColor=GREY))
        if i < n - 1:
            ax = x + bw + 2
            d.add(Line(ax, height / 2, ax + gap - 6, height / 2, strokeColor=GREEN, strokeWidth=1.4))
            d.add(Polygon([ax + gap - 4, height / 2, ax + gap - 10, height / 2 + 4, ax + gap - 10, height / 2 - 4],
                          fillColor=GREEN, strokeColor=GREEN))
    add(d)
    add(Spacer(1, 6))


def code(text):
    p(f"<font face='Courier' size='8.5'>{text}</font>")


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GREY)
    canvas.drawString(2 * cm, 1.2 * cm, "Farm Alert - how the project works")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"page {doc.page}")
    canvas.restoreState()


# =========================================================== cover
add(Spacer(1, 4 * cm))
p("Farm Alert", TITLE)
p("Lebanon crop drought early warning", SUB)
add(Spacer(1, 1 * cm))
p("How the whole project works, explained from zero", SUB)
add(Spacer(1, 2 * cm))
flow([("Satellite + weather", "NASA data\n2005-2026"), ("Machine learning", "LightGBM + kNN\n(once a month)"),
      ("Database", "PostgreSQL"), ("Website", "map, my farms,\nAI advice")], height=80, font=9)
add(Spacer(1, 2 * cm))
p("<b>Who this is for:</b> you, the project owner, starting with no knowledge of the project. Read it from start "
  "to end once; then use the glossary (section 12) and the defense questions (section 13) before your presentation.")
add(PageBreak())

p("Contents", H1)
for line in ["1. The project in one page", "2. The data: what we have", "3. The big picture: two phases",
             "4. The monthly pipeline, step by step", "5. Model 1 - LightGBM (the forecast)",
             "6. From a number to Normal / Watch / Stress, and the 'Why'", "7. Model 2 - kNN (similar past seasons)",
             "8. What happens when someone clicks 'Analyze'", "9. The AI advisor",
             "10. The website, accounts and 'My farms'", "11. Results: how good is it?", "12. Glossary",
             "13. Questions you may get in your defense", "14. How to run it"]:
    p(line)
add(PageBreak())

# =========================================================== 1
p("1. The project in one page", H1)
p("<b>The problem.</b> Farmers in Lebanon often notice drought damage only when it is too late. If they knew one "
  "month ahead that their crops would be stressed, they could irrigate, delay fertilizer, or protect young trees in time.")
p("<b>What Farm Alert does.</b> For 287 farm points across Lebanon, it:")
bullets(["<b>predicts next month's greenness</b> of the vegetation (from satellite data),",
         "turns it into a simple level: <font color='#2F5233'><b>Normal</b></font>, <font color='#C8811A'><b>Watch</b>"
         "</font> or <font color='#A8432F'><b>Stress</b></font>,",
         "explains <b>why</b>: the 2 main reasons pushing toward stress and the main reason pushing toward normal, "
         "each compared with what is normal,",
         "shows <b>similar past seasons</b> and what happened after them,",
         "writes <b>advice for the farmer's crop</b> with an AI assistant."])
p("<b>Who uses it.</b>")
bullets(["<b>Everyone</b> can browse the national map, the district pages and the model results, without an account.",
         "<b>A farmer</b> creates a free account, saves his lands in <b>My farms</b>, and checks any of them: he gets "
         "next month's level, the reasons, the evidence and up to 3 actions.",
         "<b>The Ministry or an NGO</b> sees a national map of all districts coloured by level, and each district's history."])
box("<b>The key idea:</b> healthy crops are green; stressed crops lose their green colour. Satellites measure this "
    "greenness everywhere, every 16 days. If we can predict next month's greenness, we can warn about drought "
    "before it happens.")
p("<b>The two machine-learning models</b> (both are ML; the project specification asks for exactly these two):")
table([["Model", "Its job", "Its question"], ["LightGBM", "The forecast", "What will the greenness be next month?"],
       ["kNN (k-Nearest Neighbours)", "The evidence", "When did this place look like this before, and what happened next?"]],
      [4 * cm, 3.2 * cm, W - 7.2 * cm])
p("The <b>AI assistant</b> (Google Gemini) is <b>not</b> a third ML model: it predicts nothing. It only reads the results of "
  "the two models and writes them as clear advice.")
add(PageBreak())

# =========================================================== 2
p("2. The data: what we have", H1)
p("Everything starts from five input files in <font face='Courier'>data/raw/</font>:")
table([["File", "What is inside", "Source"],
       ["lebanon-ndvi-fulldata-MOD13Q1-061-results.csv (48 MB, the big one)", "Greenness (NDVI) of 287 points, every 16 "
        "days, Dec 2004 - Sep 2026: 287 points x 501 dates = 143,787 rows, 33 columns", "NASA MODIS satellite, via NASA AppEEARS"],
       ["weather_monthly.csv", "Monthly rain (mm) and temperature (C) for each point", "NASA POWER (downloaded by our script)"],
       ["points_appeears.csv", "The 287 points: ID, district, latitude, longitude", "Project team"],
       ["lbn_admbnda_adm2_cdr_20241113.json", "The shapes of Lebanon's 26 districts (for the map)", "OCHA / CDR"],
       ["crop_rules.csv", "For 8 crops: sensitive months, what to do on Watch and on Stress", "Project team (FAO information)"]],
      [5.2 * cm, 6.8 * cm, W - 12 * cm])
p("What is NDVI (greenness)?", H2)
p("NDVI is a number computed from satellite images. Plants reflect a lot of near-infrared light and absorb red light; "
  "the more healthy leaves, the stronger this difference. The result is a number between about -0.2 and 1:")
table([["NDVI", "What the satellite sees"], ["about 0.1", "bare soil, rock, city"],
       ["0.2 - 0.4", "dry grass, sparse or stressed crops"], ["0.5 - 0.9", "dense, healthy, green crops"]], [3 * cm, W - 3 * cm])
p("What one row of the big file looks like", H2)
table([["ID", "Category", "Date", "NDVI", "Reliability"], ["P001", "Akkar", "2024-03-21", "0.46", "0 (good)"],
       ["P001", "Akkar", "2024-04-06", "0.43", "0 (good)"], ["P001", "Akkar", "2024-04-22", "0.41", "1 (marginal)"]],
      [2 * cm, 2.6 * cm, 3 * cm, 2 * cm, W - 9.6 * cm])
p("<b>Reliability</b> says if the satellite saw the ground clearly: 0 = good, 1 = marginal, 2 = snow, 3 = cloud. We keep "
  "only 0 and 1. The file also has detailed quality columns (cloud nearby, shadow, aerosol...). We checked all 33 "
  "columns: 93% of the rows we keep are 'good quality', only 1.6% have a cloud nearby and none has snow, so the data "
  "we use is already clean (section 11).")
box("<b>In short:</b> the big file is the <b>greenness history</b> of every farm point for 21 years. The weather file "
    "adds rain and temperature. These two files are all the model learns from.")
add(PageBreak())

# =========================================================== 3
p("3. The big picture: two phases", H1)
p("This is the most important page to understand. The project works in <b>two completely separate phases</b>.")
p("Phase A - once a month: the ML pipeline (offline)", H2)
flow([("Raw files", "NDVI + weather"), ("Clean", "monthly values"), ("Features", "facts per month"),
      ("LightGBM", "predict"), ("kNN", "similar seasons"), ("Database", "save all")])
p("You run one command: <font face='Courier'>python -m ml.run_pipeline</font>. In about one minute it learns from history, "
  "predicts next month for <b>all 287 points at once</b>, finds the similar seasons, tests itself, and saves everything in "
  "the database. You do this when new monthly data arrives (about once a month).")
p("Phase B - every time someone uses the website (online)", H2)
flow([("User clicks", "farm on map"), ("Back end", "find nearest point"), ("LightGBM + kNN", "run live for\nthat point"),
      ("AI advisor", "write advice"), ("Website", "show result")])
box("<b>When someone checks a farm, the back end runs the two models for that farm.</b> The trained LightGBM and the "
    "kNN search indexes are loaded once when the server starts. For a check, the server reads the nearest point's months "
    "from the database, builds its features with the same code as the pipeline, then LightGBM predicts and kNN searches "
    "(about 40 milliseconds). The map and district pages show the forecasts the pipeline saved for all 287 points.")
p("Live and saved forecasts are always identical: a trained model gives the same answer for the same data, and the "
  "satellite and weather data change only once a month. A test checks this for all 287 points. (For your own 'what if?' "
  "experiments there is also <font face='Courier'>python -m ml.test_case</font>.)")
add(PageBreak())

# =========================================================== 4
p("4. The monthly pipeline, step by step", H1)
for title, text in [
    ("Step 1 - Clean the greenness", "Remove cloudy and snowy readings (4,360 of 143,787 rows). Average the one or two "
     "16-day values of each month, so each point has one greenness value per month. If one or two months are missing, "
     "fill them with a straight line between the neighbours; longer gaps stay empty (we never invent data)."),
    ("Step 1b - Official districts", "The district names in the point list were typed by hand ('Tyre' instead of the "
     "official 'Sour'). So each point is placed in its district by its <b>coordinates</b> inside the official district "
     "shapes. Result: 287 points in 24 of the 26 districts (Beirut has no farmland)."),
    ("Step 2 - Features", "For every point and month, compute the facts the model will use (section 5), and the "
     "<b>normal</b> values: what is usual for that point in that month, computed from 2005-2020 only."),
    ("Step 3 - Train LightGBM", "The model learns from 2005-2020 how greenness changes from one month to the next."),
    ("Step 4 - Predict and explain", "Predict next month for every point, turn it into Normal / Watch / Stress, and "
     "record the reasons (section 6)."),
    ("Step 5 - kNN similar seasons", "For every point, find the 5 most similar past months (section 7)."),
    ("Step 6 - Evaluate", "Score the model on 2023-2026, years it never saw (section 11), and draw the charts."),
    ("Step 7 - Save to the database", "Write all forecasts, similar seasons, district summaries and scores into PostgreSQL."),
]:
    add(KeepTogether([Paragraph(title, H3), Paragraph(text, P)]))
p("Splitting the years: why it matters", H2)
table([["Years", "Name", "Used for"], ["2005 - 2020", "Training", "The model learns from these years"],
       ["2021 - 2022", "Validation", "To choose settings and compare ideas"],
       ["2023 - 2026", "Test", "The final exam: never seen while learning, used to score the final model"]],
      [3 * cm, 3 * cm, W - 6 * cm])
p("This is like a student: you study from old exams (training), check yourself on a mock exam (validation), and your real "
  "grade comes from an exam you have never seen (test). Splitting by <b>time</b>, never at random, guarantees the model "
  "never peeks at the future.")
add(PageBreak())

# =========================================================== 5
p("5. Model 1 - LightGBM (the forecast)", H1)
p("<b>What it predicts:</b> next month's greenness (NDVI) of one point. <b>What it uses:</b> 15 facts known at the end of "
  "this month, called <b>features</b>:")
table([["Group", "The facts (features)"],
       ["Greenness now (the strongest)", "greenness this month; last month; same month last year; this month vs. normal; "
        "the same in 'normal variations'; rising or falling since last month"],
       ["Rain", "rain this month (mm); rain of the last 3 months vs. normal (e.g. -45% = much drier); last 6 months vs. normal"],
       ["Temperature", "this month vs. normal (e.g. +2 C = hotter than usual)"],
       ["What is normal", "normal greenness for next month; how much it usually varies; the usual change into next month"],
       ["Place and time", "month of the year; the district"]], [4.2 * cm, W - 4.2 * cm])
p("How it learns", H2)
p("LightGBM looks at about 50,000 examples from 2005-2020. Each example is: <i>the facts of one month</i> + <i>what the "
  "greenness really was the next month</i>. It builds 122 small <b>decision trees</b>. Each tree is a chain of simple "
  "questions, for example:")
box("Is greenness now below 0.30?  ->  Is the 3-month rain below normal?  ->  Is next month in summer?  ->  "
    "<b>lower the forecast by 0.02</b>")
p("Each new tree corrects the mistakes of the trees before it; the final prediction is the sum of all trees. This method is "
  "called <b>gradient boosting</b>; LightGBM is a fast, popular version of it.")
p("A real example: point P253, El Nabatieh", H2)
table([["Fact at the end of September 2026", "Value", "Meaning"], ["Greenness now", "0.225", "low"],
       ["Greenness last month", "0.239", "going down"], ["Same month last year", "0.307", "last year was much greener"],
       ["Greenness vs. normal", "-0.047", "below the usual for September"], ["In 'normal variations'", "-2.2", "very unusual"],
       ["Temperature vs. normal", "+0.4 C", "slightly hot"],
       ["Normal greenness for October", "0.286", "what October usually looks like here"]],
      [6.5 * cm, 2.2 * cm, W - 8.7 * cm])
p("The 122 trees answer their questions about these facts and add up their answers: "
  "<b>predicted greenness for October = 0.253</b>.")
add(PageBreak())

# =========================================================== 6
p("6. From a number to Normal / Watch / Stress, and the 'Why'", H1)
p("A greenness of 0.25 is normal in a dry place in summer but alarming in a green place in spring. So we compare the "
  "prediction with what is <b>normal for that point and that month</b>, using the <b>z-score</b>:")
box("z = (predicted greenness - normal greenness) / usual variation<br/><br/>"
    "P253:  z = (0.253 - 0.286) / 0.024 = <b>-1.4</b>   ->   1.4 'normal variations' below the usual")
table([["z-score of the forecast", "Level"], ["above -0.15", "<font color='#2F5233'><b>Normal</b></font>"],
       ["between -0.55 and -0.15", "<font color='#C8811A'><b>Watch</b></font>"],
       ["below -0.55", "<font color='#A8432F'><b>Stress</b></font>"]], [6 * cm, W - 6 * cm])
p("P253 has z = -1.4, so the forecast is <b>Stress</b>. (The real level of a month uses fixed rules: Watch below -0.5, "
  "Stress below -1.0. A forecast is always a little cautious, so the computer learned the best cut-offs for the forecast "
  "from the training years only.)")
p("The 'Why': always 2 reasons toward stress and 1 toward normal", H2)
p("<b>SHAP</b> is a method that measures how much each fact pushed the prediction up (toward normal) or down (toward "
  "stress). Facts that describe the same thing are added together (for example 'greenness now', 'greenness vs. normal' "
  "and 'the same in normal variations' are one reason: <i>greenness this month</i>). Then the 'Why' list always shows:")
bullets(["the <b>2 strongest reasons pushing toward stress</b>,", "the <b>strongest reason pushing toward normal</b>,",
         "each one <b>next to its normal value</b> for that place and month, and how strong its effect is "
         "(strong / moderate / small)."])
p("For P253 (Stress):")
table([["Reason", "Compared with normal", "Effect"],
       ["Greenness this month: 0.23", "normal for September here: 0.27", "pushes toward stress - strong"],
       ["Rain this month: 7 mm", "normal for September here: 3 mm", "pushes toward stress - small"],
       ["Rain over the last 3 months: 9 mm", "normal for these 3 months here: 4 mm", "pushes toward normal - small"]],
      [5.2 * cm, 5.6 * cm, W - 10.8 * cm])
img(SHOTS / "why.png", width=W * 0.55, max_h=9 * cm)
p("How to read it: the field is clearly less green than usual for September (a strong push toward stress). The rain "
  "reasons have only a small effect. A 'small effect' reason is shown for completeness, not because it matters much.", SMALL)
add(PageBreak())

# =========================================================== 7
p("7. Model 2 - kNN (similar past seasons)", H1)
p("<b>kNN</b> means <b>k-Nearest Neighbours</b> (here k = 5). It is the second machine-learning model, and much simpler "
  "than LightGBM: it does not learn trees, it <b>searches the history</b>.")
p("How it works", H2)
bullets(["It describes the current month with 6 numbers: rain of the last 3 months vs. normal, rain of the last 6 months "
         "vs. normal, temperature vs. normal, greenness vs. normal, and the time of year (2 numbers).",
         "It looks in the history of the <b>same district</b> for the <b>5 months whose numbers are closest</b>.",
         "It reports what happened the month after each of them: Normal, Watch or Stress.",
         "Honesty rules: no months from the same year, and only months whose outcome was already known."])
p("Real example: P253, El Nabatieh, September 2026", H2)
table([["Similar past month", "What happened the month after"], ["August 2006", "Watch"], ["July 2007", "Normal"],
       ["October 2009", "Normal"], ["November 2012", "Watch"], ["August 2018", "Normal"]], [6 * cm, W - 6 * cm])
p("Result: 0 of 5 became stress, 2 of 5 watch or stress.")
p("Why do we need kNN if we have LightGBM?", H2)
table([["", "LightGBM", "kNN"], ["Answers", "What will happen?", "When did this happen before, and what followed?"],
       ["Output", "A number (next month's greenness) -> level", "5 real past months + what came next"],
       ["Strength", "Accurate forecast", "Evidence a farmer can understand and trust"]],
      [2.6 * cm, (W - 2.6 * cm) / 2, (W - 2.6 * cm) / 2])
bullets(["<b>Evidence:</b> 'seasons like this in 2014 and 2008 ended in drought' is easier to trust than a z-score.",
         "<b>Second opinion:</b> when both models agree, confidence is high; when they disagree (P253: LightGBM says Stress, "
         "kNN says mostly Normal), confidence is lower.",
         "<b>Proof it works:</b> on the test years, when 0 of 5 similar seasons were stressed, real stress followed only 5% "
         "of the time; when 3 of 5 were, 41%; when 5 of 5 were, 78%."])
add(PageBreak())

# =========================================================== 8
p("8. What happens when someone clicks 'Analyze'", H1)
flow([("1 Logged in?", "else: log in /\nregister"), ("2 Check input", "numbers, crop"), ("3 Inside Lebanon?", "else: error"),
      ("4 Nearest point", "of the 287"), ("5 LightGBM", "forecast, live")], height=78)
flow([("6 kNN", "similar seasons,\nlive + crop rule"), ("7 Cache?", "same question\nbefore -> reuse"), ("8 Ask the AI", "only facts,\n20 s limit"),
      ("9 Check answer", "3 guardrails"), ("10 Reply", "save + show")], height=78)
table([["Step", "What happens"],
       ["1. Logged in?", "Testing a farm needs a free account. Without a valid login token the server refuses (error 401)."],
       ["2. Check the input", "Latitude and longitude are numbers, the crop exists, irrigated is yes or no."],
       ["3. Inside Lebanon?", "If the location is outside Lebanon, the answer is an error message."],
       ["4. Nearest point", "The closest of the 287 monitored points. If it is more than 15 km away, a warning is added."],
       ["5. Run LightGBM", "The model predicts next month for that point: greenness, z-score, level, and the reasons."],
       ["6. Run kNN", "The search finds the 5 most similar past seasons; the crop's rule row is read."],
       ["7. Cache", "If the same question was asked before, the saved answer is returned at once (no AI cost)."],
       ["8. Ask the AI", "A small package of facts + fixed instructions is sent to the AI, Gemini (limit 20 seconds)."],
       ["9. Check the answer", "Three guardrails (section 9). If rejected: one retry; then the rule-based fallback."],
       ["10. Reply", "The answer is saved (cache) and shown on the page."]], [3.6 * cm, W - 3.6 * cm])
add(PageBreak())

# =========================================================== 9
p("9. The AI advisor", H1)
p("The AI (Google's language model <font face='Courier'>gemini-3.5-flash-lite</font>; OpenAI models also work) receives the facts package and "
  "writes a one-sentence summary, the reasons, the evidence, up to 3 actions with reasons, a confidence level and a "
  "disclaimer, in English or Arabic.")
box("<b>The rule:</b> the ML models decide the risk; the AI only explains it and suggests actions from the crop rules. "
    "The AI never changes the forecast.")
p("The three guardrails (safety checks)", H2)
table([["Check", "Why"], ["1. The answer must be valid JSON in the agreed format", "So the website can always display it."],
       ["2. Its level must equal the forecast level", "The AI is not allowed to say 'Normal' when the model says 'Stress'."],
       ["3. Every number it writes must appear in the facts", "Stops invented doses, dates or percentages."]],
      [7 * cm, W - 7 * cm])
p("The fallback: the app always answers", H2)
p("If the AI's answer fails the checks twice, takes longer than 20 seconds, or there is no AI key, a <b>rule-based "
  "fallback</b> builds the same kind of answer from the crop rules (for example, the 'action if stress' for olives). The "
  "page then shows a small note: 'The AI assistant was not available'. So the app works even offline.")
p("To switch on the real AI, put your Gemini key in the <font face='Courier'>.env</font> file: "
  "<font face='Courier'>OPENAI_API_KEY</font>, with <font face='Courier'>OPENAI_BASE_URL</font> and "
  "<font face='Courier'>LLM_MODEL</font> as shown in <font face='Courier'>.env.example</font>.")
add(PageBreak())

# =========================================================== 10
p("10. The website, accounts and 'My farms'", H1)
p("Public pages (no account needed), in English and Arabic (Arabic switches the page to right-to-left):")
p("National map", H3)
img(SHOTS / "home.png", max_h=9.5 * cm)
p("Each district is coloured by its level for the chosen month (here April 2022, a dry month). Clicking a district opens "
  "its page with the level timeline, greenness and rain vs. normal, and its points.", SMALL)
p("District page", H3)
img(SHOTS / "district.png", max_h=8 * cm)
add(PageBreak())
p("Accounts: browse freely, register to test a farm", H2)
bullets(["Anyone can see the map and the district pages.",
         "On 'Check my farm' a visitor sees the form, but the Analyze button is replaced by 'Log in / Register'.",
         "Passwords are stored only as secure hashes (never as plain text); a login lasts 7 days; each farmer sees only his own farms."])
img(SHOTS / "gate.png", max_h=8 * cm)
add(PageBreak())
p("My farms", H3)
img(SHOTS / "farms.png", max_h=11 * cm)
p("A farmer saves several lands (name, place on the map, crop, irrigated). Each saved farm shows its current level, its "
  "district and its nearest monitored point. 'Check this farm' opens the full check in one click; Edit and Delete do "
  "what they say.", SMALL)
add(PageBreak())
p("Check my farm (the result)", H3)
img(SHOTS / "check.png", max_h=12 * cm)
add(PageBreak())

# =========================================================== 11
p("11. Results: how good is it?", H1)
p("All results are on the <b>test years 2023-2026</b> (12,780 forecasts the model never saw). We compare with two simple "
  "'baselines' that need no ML: <b>persistence</b> (next month = this month) and <b>climatology</b> (next month = the "
  "normal value). A model is only useful if it beats them.")
w3 = (W - 6.6 * cm) / 3
table([["", "LightGBM", "Persistence", "Climatology"],
       ["Average error (MAE, lower is better)", "<b>0.0364</b>", "0.0481", "0.0496"], ["R² (1 = perfect)", "<b>0.873</b>", "0.764", "0.772"],
       ["Stress F1 (0 to 1, higher is better)", "<b>0.450</b>", "0.429", "0"],
       ["At-risk months caught (watch or stress)", "<b>66%</b>", "60%", "0%"],
       ["Stress months wrongly forecast 'Normal'", "<b>23%</b>", "31%", "100%"]], [6.6 * cm, w3, w3, w3])
bullets(["The forecast error is <b>24% lower</b> than persistence and 27% lower than climatology, and better in every district.",
         "<b>77%</b> of real stress months were flagged Watch or Stress one month ahead (the early warning).",
         "The worst mistake, telling a farmer 'Normal' before a stress month, is reduced from 31% to 23%."])
img(ROOT / "reports" / "mae_bars.png", width=W * 0.7)
p("We tried 17 ways to do better - none won", H2)
p("Every idea was trained on 2005-2020 and compared on the validation years 2021-2022 (the test years were never used "
  "to choose). The final model scores stress F1 <b>0.482</b> there.")
table([["Idea", "Validation stress F1"], ["<b>Final model (kept)</b>", "<b>0.482</b>"],
       ["More information: district context, stress trend, last year's next month", "0.437 - 0.461"],
       ["Other settings: 5-model average, slower learning, bigger / smaller trees, Huber loss", "0.424 - 0.473"],
       ["A LightGBM classifier that predicts the level directly (3 versions)", "0.452 - 0.475"],
       ["Other data preparation: stricter quality flags, monthly maximum (all 33 columns checked)", "0.430 - 0.458"]],
      [W - 4 * cm, 4 * cm])
add(PageBreak())
p("Honest limits (say them in your defense)", H2)
bullets(["Stress detection is good but not perfect: about half of the stress months get the exact label 'Stress'.",
         "The limit is the <b>data</b>, not the model: one noisy greenness value per month, coarse weather (only 8 NASA "
         "weather cells cover Lebanon), and irrigation decisions that no data records.",
         "The way to better results is better inputs: finer rainfall (CHIRPS), soil moisture (SMAP or ERA5-Land), crop maps."])
p("What drives the forecast", H2)
img(ROOT / "reports" / "shap_importance.png", width=W * 0.9)
p("Blue = current conditions, grey = place and season. The normal greenness for next month and today's greenness matter "
  "most; rain and temperature help less because the weather data is coarse.", SMALL)
img(ROOT / "reports" / "example_series.png", width=W, max_h=10 * cm)
p("Three example points: actual greenness (black), the forecast (blue) and normal (dotted).", SMALL)
add(PageBreak())

# =========================================================== 12
p("12. Glossary", H1)
table([["Word", "Simple meaning"],
       ["NDVI / greenness", "A satellite number (about -0.2 to 1) that says how green and healthy the vegetation is."],
       ["Feature", "One fact given to the model, e.g. 'rain of the last 3 months vs. normal'."],
       ["Target", "What the model must predict: next month's greenness."],
       ["Training / Validation / Test", "Years to learn from (2005-2020) / to compare ideas (2021-2022) / for the final, honest score (2023-2026)."],
       ["Normal / climatology", "The average value for a point and a calendar month, from 2005-2020."],
       ["Anomaly", "How far a value is from normal (e.g. rain -45% = 45% below normal)."],
       ["z-score / normal variations", "An anomaly divided by the usual year-to-year variation: how unusual a value is."],
       ["LightGBM", "A machine-learning model made of many small decision trees (gradient boosting)."],
       ["Decision tree", "A chain of yes/no questions that ends in a number."],
       ["kNN", "k-Nearest Neighbours: finds the k most similar past cases (here 5 past months)."],
       ["SHAP", "A method that measures how much each fact pushed a prediction up or down."],
       ["Baseline", "A simple rule without ML (e.g. 'next month = this month') that a model must beat."],
       ["MAE", "Mean Absolute Error: the average size of the forecast's mistakes."],
       ["Precision / Recall / F1", "Precision: when it says Stress, how often it is right. Recall: of the real Stress "
        "months, how many it caught. F1: one number combining both."],
       ["Data leakage", "Accidentally letting the model see the future. We prevent it by splitting by time."],
       ["Pipeline", "The chain of steps run in order (clean -> features -> train -> predict -> save)."],
       ["API / back end", "The server program (Flask) that the website asks for data."],
       ["Database", "Where all results, accounts and farms are stored (PostgreSQL)."],
       ["Token", "A signed 'ticket' the website gets after login and sends with each request (valid 7 days)."],
       ["Password hash", "A one-way scrambled form of the password; the real password is never stored."],
       ["LLM / AI advisor", "A language model (Gemini) that writes the advice from the facts."],
       ["Guardrail / Fallback", "An automatic check that rejects a bad AI answer / the rule-based answer used instead."]],
      [4.2 * cm, W - 4.2 * cm])
add(PageBreak())

# =========================================================== 13
p("13. Questions you may get in your defense", H1)
for q, a in [
    ("Why did you use machine learning and not just rules?", "Because the model is 24% more accurate than the simple rule "
     "'next month = this month', and it catches more stress months with fewer false alarms."),
    ("Why two models?", "LightGBM gives the forecast; kNN gives the evidence (similar past seasons) and a second opinion "
     "that sets the confidence. Both are ML; the specification required exactly these two."),
    ("Is the AI making the prediction?", "No. The ML models make the prediction. The AI only writes the advice from the "
     "facts, and three automatic checks reject any answer that changes the level or invents a number."),
    ("Did you look at the data before training?", "Yes. We checked row counts, dates, missing and duplicate rows, values "
     "out of range, all 33 columns and the quality flags, the weather and the coordinates. We found and fixed an empty "
     "'-3000' value, a weather-grid bug, hand-typed district names, and noted the unusual year 2026."),
    ("How do you know the model is not cheating?", "We split by time: it learned from 2005-2020, ideas were compared on "
     "2021-2022, and it was scored on 2023-2026, which it never saw. The 'normal' values use training years only, and an "
     "automatic test checks that no feature uses next month's data."),
    ("Why is stress detection not higher?", "The data is the limit: one noisy greenness value per month, coarse weather "
     "and irrigation decisions that no data records. We tested 17 improvements fairly; none beat the final model."),
    ("Why does the ML not run when a user clicks?", "The data changes once a month, so the forecast is computed once a "
     "month for all points and stored. A click only reads it. This makes the website fast and consistent."),
    ("Why must a farmer register?", "Browsing is free. Testing a farm uses the AI (which has a cost) and saving farms needs "
     "to know who owns them, so it needs an account. Passwords are stored only as hashes."),
    ("What happens if the AI service is down?", "After a 20-second limit or two rejected answers, the rule-based fallback "
     "answers from the crop rules. The app always works, even offline."),
    ("What would you improve next?", "Better inputs: finer rainfall (CHIRPS), soil moisture (SMAP or ERA5-Land), real crop "
     "maps and the farmers' irrigation information."),
]:
    add(KeepTogether([Paragraph(f"<b>Q: {q}</b>", P), Paragraph(f"A: {a}", BUL), Spacer(1, 4)]))
add(PageBreak())

# =========================================================== 14
p("14. How to run it", H1)
p("Once (setup):", H3)
code("sudo -u postgres psql -c \"CREATE USER drought WITH PASSWORD 'drought';\" -c \"CREATE DATABASE drought OWNER drought;\"")
code("cp .env.example .env      (set SECRET_KEY; OPENAI_API_KEY is optional)")
code("python -m venv .venv  and  source .venv/bin/activate")
code("pip install -r backend/requirements.txt")
p("Every month (new data):", H3)
code("python -m ml.run_pipeline   - clean, train, predict, save (about 1 minute)")
p("To use the website:", H3)
code("flask --app backend.wsgi run --port 5000   - the back end")
code("cd frontend &amp;&amp; npm install &amp;&amp; npm run dev   - the website, then open http://localhost:5180")
p("To check everything:", H3)
code("python -m pytest -q   - 48 automatic tests (cleaning, no leakage, API, AI guardrails, accounts, reasons)")
code("python -m ml.test_case --point P001 --rain3 -70 --temp 2.5 --ndvi 0.30   - try your own 'what if?'")
add(Spacer(1, 12))
p("More details: <font face='Courier'>README.md</font> (the whole app) and <font face='Courier'>README_ML.md</font> "
  "(the machine learning, with all numbers).", SMALL)

doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                        bottomMargin=2 * cm, title="Farm Alert - how the project works", author="Farm Alert team")
doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
for f in SHOTS.glob("_crop_*.png"):
    f.unlink()
print("written", OUT)
