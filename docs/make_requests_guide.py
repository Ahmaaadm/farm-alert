"""Builds docs/Farm_Alert_Requests_Explained.pdf: how every user request is handled, with real examples.

The examples (docs/api_examples.json) were captured from the running app with a temporary demo account.
    pip install reportlab
    python docs/make_requests_guide.py
"""
import json
import textwrap
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

DOCS = Path(__file__).resolve().parent
EX = json.loads((DOCS / "api_examples.json").read_text(encoding="utf-8"))
OUT = DOCS / "Farm_Alert_Requests_Explained.pdf"

GREEN, LIGHT, GREY = colors.HexColor("#2F5233"), colors.HexColor("#F1F4EF"), colors.HexColor("#52514e")
CODEBG, RED, AMBER = colors.HexColor("#F6F7F5"), colors.HexColor("#A8432F"), colors.HexColor("#C8811A")
W = A4[0] - 4 * cm

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], textColor=GREEN, fontSize=19, spaceAfter=8, spaceBefore=2)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], textColor=GREEN, fontSize=13, spaceBefore=10, spaceAfter=5)
P = ParagraphStyle("P", parent=ss["BodyText"], fontSize=10.3, leading=14.5, spaceAfter=5)
SMALL = ParagraphStyle("S", parent=P, fontSize=8.8, leading=12, textColor=GREY)
NUM = ParagraphStyle("N", parent=P, leftIndent=16, bulletIndent=2, spaceAfter=3)
BUL = ParagraphStyle("B", parent=P, leftIndent=14, bulletIndent=4, spaceAfter=2)
BOX = ParagraphStyle("BOX", parent=P, backColor=LIGHT, borderColor=GREEN, borderWidth=0.8, borderPadding=7,
                     spaceBefore=6, spaceAfter=10)
CODE = ParagraphStyle("CODE", fontName="Courier", fontSize=7.6, leading=9.4, backColor=CODEBG, borderPadding=6,
                      borderColor=colors.HexColor("#dfe3db"), borderWidth=0.5, spaceBefore=3, spaceAfter=9)
CELL = ParagraphStyle("C", parent=P, fontSize=9.2, leading=12, spaceAfter=0)
HEAD = ParagraphStyle("CH", parent=CELL, fontName="Helvetica-Bold", textColor=colors.white)
TITLE = ParagraphStyle("T", parent=H1, fontSize=28, leading=34, alignment=TA_CENTER)
SUB = ParagraphStyle("ST", parent=P, fontSize=12.5, alignment=TA_CENTER, textColor=GREY)

story = []
add = story.append


def p(t, s=P):
    add(Paragraph(t, s))


def steps(items):
    for i, t in enumerate(items, 1):
        add(Paragraph(t, NUM, bulletText=f"{i}."))


def bullets(items):
    for t in items:
        add(Paragraph(t, BUL, bulletText="•"))


def box(t):
    add(Paragraph(t, BOX))


def table(rows, widths):
    data = [[Paragraph(str(c), HEAD) for c in rows[0]]] + [[Paragraph(str(c), CELL) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d4d8d0")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("BACKGROUND", (0, 0), (-1, 0), GREEN), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    st += [("BACKGROUND", (0, i), (-1, i), LIGHT) for i in range(2, len(rows), 2)]
    t.setStyle(TableStyle(st))
    add(t)
    add(Spacer(1, 6))


def trim(obj, depth=0, max_list=2, max_str=70):
    """Shorten an API answer for printing: first items of long lists, cut long strings."""
    if isinstance(obj, dict):
        return {k: trim(v, depth + 1, max_list, max_str) for k, v in obj.items()}
    if isinstance(obj, list):
        if len(obj) > max_list:
            return [trim(v, depth + 1, max_list, max_str) for v in obj[:max_list]] + [f"... {len(obj) - max_list} more"]
        return [trim(v, depth + 1, max_list, max_str) for v in obj]
    if isinstance(obj, str) and len(obj) > max_str:
        return obj[:max_str] + "..."
    return obj


def code(text):
    lines = []
    for line in text.splitlines():
        lines += textwrap.wrap(line, 105, subsequent_indent="    ", break_long_words=True) or [""]
    add(Preformatted("\n".join(lines), CODE))


def request(name, extra_query=""):
    e = EX[name]
    line = f"{e['method']} {e['path']}"
    if e["body"] is not None:
        body = dict(e["body"])
        if "password" in body:
            body["password"] = "********"
        line += "\n" + json.dumps(body, ensure_ascii=False, indent=1)
    if name in ("me", "recommend", "recommend_cached", "farm_add", "farm_bad", "farms", "history", "history_one"):
        line += "\nheader  Authorization: Bearer <login token>"
    code(line)


def answer(name, keep=None, max_list=2):
    e = EX[name]
    r = e["response"]
    if keep:
        r = {k: r[k] for k in keep if k in r}
    if isinstance(r, dict) and "token" in r:
        r = {**r, "token": r["token"][:24] + "...(signed, 7 days)"}
    code(f"status {e['status']}\n" + json.dumps(trim(r, max_list=max_list), ensure_ascii=False, indent=1))


def flow(boxes, height=62, font=8.2):
    n, gap = len(boxes), 14
    bw = (W - gap * (n - 1)) / n
    d = Drawing(W, height)
    for i, (title, sub) in enumerate(boxes):
        x = i * (bw + gap)
        d.add(Rect(x, 4, bw, height - 8, rx=6, ry=6, fillColor=LIGHT, strokeColor=GREEN, strokeWidth=1))
        d.add(String(x + bw / 2, height / 2 + 5, title, textAnchor="middle", fontName="Helvetica-Bold", fontSize=font))
        for k, s in enumerate(sub.split("\n")):
            d.add(String(x + bw / 2, height / 2 - 7 - k * 9, s, textAnchor="middle", fontName="Helvetica",
                         fontSize=font - 1.4, fillColor=GREY))
        if i < n - 1:
            ax = x + bw + 1
            d.add(Line(ax, height / 2, ax + gap - 4, height / 2, strokeColor=GREEN, strokeWidth=1.3))
            d.add(Polygon([ax + gap - 2, height / 2, ax + gap - 7, height / 2 + 3.5, ax + gap - 7, height / 2 - 3.5],
                          fillColor=GREEN, strokeColor=GREEN))
    add(d)
    add(Spacer(1, 4))


def section(title, does, url, files):
    add(PageBreak())
    p(title, H1)
    table([["The user...", "Request", "Code that handles it"], [does, f"<font face='Courier'>{url}</font>", files]],
          [5.6 * cm, 5.4 * cm, W - 11 * cm])


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GREY)
    canvas.drawString(2 * cm, 1.2 * cm, "Farm Alert - how each request is handled")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"page {doc.page}")
    canvas.restoreState()


# ================================================================ cover
add(Spacer(1, 3.5 * cm))
p("Farm Alert", TITLE)
p("How every user request is handled", SUB)
p("step by step, with real examples from the running app", SUB)
add(Spacer(1, 1.5 * cm))
flow([("Browser", "React website\nlocalhost:5180"), ("Flask API", "backend/\nlocalhost:5000/api"),
      ("PostgreSQL", "forecasts, users,\nfarms, history"), ("Gemini AI", "writes the advice\n(optional)")], height=72, font=9)
add(Spacer(1, 1.2 * cm))
box("<b>How to read this document.</b> Each section is one thing a user does on the website. For each one you see: "
    "what the user does, the exact request the website sends to the server, every step the server takes, which "
    "database tables it reads or writes, the real answer (shortened), and what happens when something is wrong. "
    "All examples were captured from the running app; the demo account used was deleted afterwards.")
p("<b>Written for:</b> the project owner, to understand and explain the system in the defense.", SMALL)

# ================================================================ big picture
add(PageBreak())
p("0. The big picture: two moments", H1)
p("The database is filled once a month by the machine-learning pipeline: the map and district pages <b>read</b> its "
  "saved forecasts. Checking a farm (and opening its point) <b>runs the trained models live</b> for that one point. "
  "Users also write accounts, farms and history.")
p("Moment 1 - once a month (offline, before any user)", H2)
flow([("New data", "NASA NDVI +\nweather"), ("Clean + features", "monthly values,\nvs. normal"),
      ("LightGBM", "next month's\ngreenness"), ("Level + reasons", "z-score, cut-offs,\n'what if normal'"),
      ("kNN", "5 similar\nseasons"), ("Save", "PostgreSQL")])
p("Command: <font face='Courier'>python -m ml.run_pipeline</font> (about 1-2 minutes). It forecasts all 287 points at once.")
p("Moment 2 - every user request (online, milliseconds)", H2)
flow([("User action", "click, form"), ("Website", "React sends an\nHTTP request"), ("Flask API", "checks input,\nlogin, rules"),
      ("Models + DB", "runs LightGBM,\nkNN or reads"), ("Answer", "JSON shown\non the page")])
box("<b>Key idea:</b> the trained models are loaded once when the server starts. 'Check my farm' and the point page run "
    "LightGBM and kNN live for one point (about 40 ms); the answer equals the saved one, which a test checks for all "
    "287 points. 'Check my farm' also asks the AI (Gemini) to write advice.")
p("All requests at a glance", H2)
table([["#", "What the user does", "Request", "Login?"],
       ["1", "Opens the website", "GET /api/meta", "no"], ["2", "Looks at the national map / picks a month", "GET /api/map?month=", "no"],
       ["3", "Opens a district", "GET /api/districts/&lt;code&gt;", "no"], ["4", "(Developer) reads the model scores - no web page", "GET /api/model/metrics", "no"],
       ["5", "Registers", "POST /api/auth/register", "no"], ["6", "Logs in", "POST /api/auth/login", "no"],
       ["7", "Comes back later (stays logged in)", "GET /api/auth/me", "yes"],
       ["8", "Checks a farm (Analyze)", "POST /api/recommend", "yes"],
       ["9", "Sees the greenness chart of the result", "GET /api/points/&lt;id&gt;", "no"],
       ["10", "Saves / lists / edits / deletes farms", "POST, GET, PUT, DELETE /api/farms", "yes"],
       ["11", "Opens history, reopens or deletes a check", "GET, DELETE /api/history", "yes"],
       ["12", "Switches language, logs out", "(no request)", "-"]],
      [0.8 * cm, 7.2 * cm, 6.2 * cm, W - 14.2 * cm])

# ================================================================ 1 meta
section("1. Opening the website", "Opens http://localhost:5180", "GET /api/meta",
        "backend/app/routes/national_map.py (meta)")
p("The first thing every page needs: which months exist, which crops can be chosen, and which model version is live.")
flow([("Browser", "page loads"), ("GET /api/meta", ""), ("Read DB", "predictions,\ndistrict_summary,\ncrop_rules, model_metrics"),
      ("Answer", "months, crops,\nversion")])
p("How the server handles it", H2)
steps(["Finds the latest forecast month: <font face='Courier'>max(target_month)</font> in <b>predictions</b> (here October 2026).",
       "Lists every month that has a district summary (2021-01 ... 2026-10) for the month picker.",
       "Lists the crops from <b>crop_rules</b> (the crop menu is never hard-coded).",
       "Reads the current model version from <b>model_metrics</b>.",
       "Returns everything as JSON. The website keeps it in memory for 5 minutes."])
p("Request and real answer", H2)
request("meta")
answer("meta", max_list=3)

# ================================================================ 2 map
section("2. The national map", "Looks at the map, or picks another month (e.g. April 2022)", "GET /api/map?month=2022-04",
        "backend/app/routes/national_map.py")
flow([("Pick month", "dropdown"), ("Check month", "format YYYY-MM,\nmonth exists?"), ("Read districts", "26 districts +\ndistrict_summary"),
      ("National %", "from predictions"), ("Answer", "map colours,\ncards, ranking")])
p("How the server handles it", H2)
steps(["Checks the month: it must look like YYYY-MM (else error 400) and must exist (else error 404). No month = latest.",
       "Reads all 26 districts and joins their summary for that month (<b>district_summary</b>): share of points in "
       "normal / watch / stress and the district level. A district is <i>stress</i> if at least 40% of its points are "
       "stress, <i>watch</i> if watch + stress reach 40%, otherwise <i>normal</i>. Beirut has no farm points: no data.",
       "Computes the national shares from all point forecasts of that month (<b>predictions</b>).",
       "Ranks the districts most at risk (most stress, then most watch) for the 'Districts at risk' card.",
       "The website colours each district polygon (from the GeoJSON file) by its level and fills the ranking panel."])
p("Request and real answer (April 2022, a dry month)", H2)
request("map")
answer("map")
p("If the month is wrong", H2)
bullets(["<font face='Courier'>?month=2026-13</font> -> 400 'month: String should match pattern ...'",
         "<font face='Courier'>?month=2019-01</font> -> 404 'No forecast for month 2019-01' (forecasts start in 2021)."])

# ================================================================ 3 district
section("3. A district page", "Clicks a district on the map (here Zahle, code LB25)", "GET /api/districts/LB25",
        "backend/app/routes/districts.py")
flow([("Click district", "on the map"), ("Find district", "districts table"), ("60-month history", "monthly_data\n(average of points)"),
      ("Trend + points", "district_summary,\npredictions"), ("Answer", "charts, table,\nmini map")])
p("How the server handles it", H2)
steps(["Finds the district by its official code (else error 404 'Unknown district').",
       "Builds 60 months of history: for each month, the average greenness and rain of the district's points and their "
       "normals (<b>monthly_data</b>). These feed the two charts.",
       "Reads the district level for the last 24 forecasts (<b>district_summary</b>) for the coloured timeline.",
       "Reads each point's latest forecast (level, z-score) from <b>predictions</b> for the table and the mini map.",
       "The website also computes the headline cards (e.g. rain of the last 12 months vs. normal) from this answer."])
p("Request and real answer", H2)
request("district")
answer("district")

# ================================================================ 4 metrics
section("4. Model scores (no web page)", "Nobody on the website: the About page was removed; the scores are kept for the report",
        "GET /api/model/metrics", "backend/app/routes/metrics.py")
p("The website has no 'About the model' page any more, but the scores stay available for the report: in "
  "<font face='Courier'>artifacts/metrics.json</font>, in README_ML.md and through this request. Nothing is computed "
  "live: the scores were calculated by "
  "<font face='Courier'>ml/evaluate.py</font> during the monthly pipeline, on test years 2023-2026 that the model "
  "never saw, and stored in <b>model_metrics</b>.")
steps(["Reads the latest row of <b>model_metrics</b> (the content of artifacts/metrics.json).",
       "Returns it as JSON: errors vs. baselines, confusion matrix, stress scores, early warning, kNN table and "
       "feature importance."])
p("Request and real answer (main parts)", H2)
request("metrics")
r = EX["metrics"]["response"]
code("status 200\n" + json.dumps({"model_version": r["model_version"], "test_period": r["test_period"],
                                  "regression": {k: {kk: round(vv, 4) for kk, vv in v.items()} for k, v in r["regression"].items()},
                                  "levels.LightGBM": {k: round(v, 3) for k, v in r["levels"]["LightGBM"].items()
                                                      if isinstance(v, float)},
                                  "lead_time_backtest.pct_warned_watch_or_stress":
                                      round(r["lead_time_backtest"]["pct_warned_watch_or_stress"], 1)}, indent=1))

# ================================================================ 5 register
section("5. Register", "Fills name, e-mail, password and clicks 'Create account'", "POST /api/auth/register",
        "backend/app/routes/auth.py, services/accounts.py")
flow([("Form", "name, e-mail,\npassword"), ("Validate", "e-mail format,\npassword >= 8"), ("Hash password", "scrypt, never\nstored in clear"),
      ("Save user", "users table"), ("Token", "signed, 7 days")])
p("How the server handles it", H2)
steps(["Checks the input with pydantic: name 1-80 characters, a valid e-mail, password at least 8 characters (else 400).",
       "Turns the e-mail into lower case, so 'Ali@X.com' and 'ali@x.com' are the same account.",
       "<b>Hashes the password</b> (werkzeug, scrypt with a random salt). Only this hash is stored: nobody, not even "
       "the admin, can read the password back.",
       "Inserts the user into <b>users</b>. If the e-mail already exists the database refuses it -> 409 'An account "
       "with this e-mail already exists'.",
       "Creates a <b>login token</b>: the user id, signed with SECRET_KEY (itsdangerous). It cannot be forged and "
       "expires after 7 days.",
       "The website saves the token in the browser (localStorage) and sends it with every later request."])
p("Request and real answer", H2)
request("register")
answer("register")

# ================================================================ 6 login
section("6. Log in", "Types e-mail and password and clicks 'Log in'", "POST /api/auth/login", "backend/app/routes/auth.py")
steps(["Validates the input (e-mail format).",
       "Looks for the user by e-mail (lower case) in <b>users</b>.",
       "Compares the password with the stored hash (<font face='Courier'>check_password_hash</font>).",
       "If the e-mail is unknown <b>or</b> the password is wrong, the answer is the <b>same</b> error 401 'Wrong e-mail "
       "or password.' - so nobody can find out which e-mails have an account.",
       "If correct: a new signed token (7 days) and the user's name and e-mail."])
p("Correct password", H2)
request("login")
answer("login")
p("Wrong password", H2)
request("login_wrong")
answer("login_wrong")

# ================================================================ 7 me
section("7. Staying logged in", "Closes the tab and comes back later", "GET /api/auth/me", "services/accounts.py (login_required)")
steps(["When the website starts, it finds a saved token in the browser and asks the server who it belongs to.",
       "The server reads the header <font face='Courier'>Authorization: Bearer &lt;token&gt;</font>, checks the "
       "signature with SECRET_KEY and the age (max 7 days).",
       "If valid, it reads the user from <b>users</b> and answers with name and e-mail; the header then shows the name, "
       "'My farms', 'History' and 'Log out'.",
       "If invalid or expired -> 401; the website forgets the token and shows 'Log in' again.",
       "The same check (<font face='Courier'>@login_required</font>) protects every private request: farm check, "
       "farms and history."])
request("me")
answer("me")

# ================================================================ 8 recommend
section("8. Check my farm (the main request)", "Clicks the field on the map (or types coordinates), chooses the crop and "
        "irrigated yes/no, clicks 'Analyze'", "POST /api/recommend",
        "routes/recommend.py, services/live_forecast.py, location.py, reasons.py, ai/farm_advice.py, ai/provider.py, ai/fallback.py")
p("Real example: a citrus orchard near Saida, not irrigated (latitude 33.446, longitude 35.3106).")
flow([("1 Logged in?", "token check"), ("2 Valid input?", "numbers, crop,\nlanguage"), ("3 In Lebanon?", "polygon +2 km"),
      ("4 Nearest point", "of the 287"), ("5 Forecast", "LightGBM, live")], height=64)
flow([("6 Evidence", "kNN, live +\ncrop rule"), ("7 Cache?", "same question\nbefore?"), ("8 AI advice", "Gemini or\nrule fallback"),
      ("9 Guardrails", "3 checks"), ("10 Save + reply", "cache, history,\nanswer")], height=64)
p("How the server handles it, step by step", H2)
steps(["<b>Logged in?</b> The token is checked. Without it: 401 'Please log in or register to test a farm.' "
       "(browsing is free; testing a farm needs an account).",
       "<b>Valid input?</b> lat/lon are numbers in range, crop is text, irrigated is true/false, language is en or ar "
       "(else 400). The crop must exist in <b>crop_rules</b> (e.g. 'bananas' -> 400 with the list of crops).",
       "<b>Inside Lebanon?</b> The point must be inside the district polygons (with a 2 km margin for the simplified "
       "border). Else 400 'Location is outside Lebanon'.",
       "<b>Nearest monitored point:</b> the distance to each of the 287 points is computed (haversine, km on the globe) "
       "and the closest is used - here P219 in Saida, 0 km. If it is more than 15 km away, a warning is added.",
       "<b>Run LightGBM for that point:</b> its months are read from <b>monthly_data</b>, its 15 features are built and the "
       "model predicts: level Watch, predicted greenness 0.394 vs. normal 0.409, z = -0.33, and the reasons.",
       "<b>Run kNN:</b> it searches the 5 most similar past seasons in the same district - here 2 of 5 became "
       "stress - and the crop's rule row (<b>crop_rules</b>: what to do for citrus on watch / stress).",
       "<b>Cache:</b> a key 'point | month | crop | irrigated | language | model version' is looked up in "
       "<b>recommendations</b>. If the same question was answered before, that answer is reused at once (no AI cost).",
       "<b>AI advice:</b> a small JSON 'facts package' (place, crop, forecast, reasons, similar seasons, crop rule, "
       "sensitive period) is sent to the AI (Gemini) with fixed instructions: use only these facts, invent no numbers, at most "
       "3 actions, answer in JSON, in the chosen language. Time limit 20 seconds. Without an API key this step is "
       "skipped and the rule-based fallback writes the advice from the crop rule.",
       "<b>Three guardrails</b> check the AI answer: (1) valid JSON in the agreed format, (2) its level equals the "
       "forecast level, (3) every number it writes appears in the facts. If one fails: one retry with the error "
       "message; if it fails again, the rule-based fallback is used.",
       "<b>Save and reply:</b> the answer is stored in the cache (<b>recommendations</b>) and a full snapshot in the "
       "user's history (<b>checks</b>); the website shows the coloured result card and the greenness chart."])
p("Request", H2)
request("recommend")
p("Real answer (shortened)", H2)
answer("recommend", max_list=3)
p("How the 'Why' reasons are made", H2)
p("For each factor the pipeline asked the model: <i>what would the forecast be if this factor were normal for this "
  "place and month?</i> If the forecast would be higher, the factor pushes toward stress; if lower, toward normal. "
  "The model obeys the rule 'more rain can never lower the forecast', so rain above normal is never shown as pushing "
  "toward stress. Here: greenness 0.35 vs. normal 0.39 pushes toward stress; rain 19 mm vs. normal 6 mm pushes toward "
  "normal.")
p("Same question a second time", H2)
p("The second identical request returns the stored answer immediately: <font face='Courier'>\"cached\": "
  f"{str(EX['recommend_cached']['response']['cached']).lower()}</font>. It is still saved again in the user's history.")
p("Errors", H2)
p("Not logged in:", SMALL)
request("recommend_no_login")
answer("recommend_no_login")

# ================================================================ 9 point
section("9. The greenness chart under the result", "Sees the chart 'last 24 months and forecast' under the result",
        "GET /api/points/P219", "backend/app/routes/points.py")
steps(["After the result arrives, the website asks for the details of the nearest point (P219).",
       "The server reads the point (<b>points</b>, <b>districts</b>), its last 24 months of greenness and normals "
       "(<b>monthly_data</b>), and runs LightGBM (forecast + reasons) and kNN (similar seasons) for it, live.",
       "The website draws the black line (real greenness), the dashed line (normal) and the coloured dot (forecast)."])
request("point")
answer("point")
p("Nearest point only", H2)
p("The same server logic is also available alone; outside Lebanon it refuses:", SMALL)
request("nearest")
answer("nearest")
request("nearest_outside")
answer("nearest_outside")

# ================================================================ 10 farms
section("10. My farms", "Saves a field with a name, crop and irrigation; sees all saved farms; edits or deletes one",
        "POST / GET / PUT / DELETE /api/farms", "backend/app/routes/farms.py")
flow([("Add farm", "map click +\nname, crop"), ("Checks", "login, inside\nLebanon, crop"), ("Save", "farms table\n(owner = user)"),
      ("List", "nearest point +\nlatest level"), ("Card", "level badge,\nCheck this farm")])
p("Saving a farm", H2)
steps(["Login check (401 otherwise).",
       "Input check: name 1-80 characters, lat/lon numbers, crop exists, location inside Lebanon (else 400). "
       "Maximum 50 farms per user.",
       "Inserts the farm into <b>farms</b> with <font face='Courier'>user_id</font> = the logged-in user.",
       "Answers with the farm plus its nearest point and that point's latest forecast."])
request("farm_add")
answer("farm_add")
p("Listing my farms", H2)
steps(["Reads only the farms whose <font face='Courier'>user_id</font> is the logged-in user (another user's farms are "
       "never visible).",
       "For each farm: finds the nearest point and reads its latest forecast, so every card shows Normal / Watch / Stress.",
       "'Check this farm' opens 'Check my farm' with the farm already filled in and runs request 8 automatically."])
request("farms")
answer("farms")
p("Editing and deleting", H2)
bullets(["<font face='Courier'>PUT /api/farms/&lt;id&gt;</font>: same checks as saving, then updates the row.",
         "<font face='Courier'>DELETE /api/farms/&lt;id&gt;</font>: deletes the row (answer 204, no content).",
         "Both first check that the farm belongs to the user; another user's farm id gives 404 'Farm not found'."])
p("A farm in the sea", H2)
request("farm_bad")
answer("farm_bad")

# ================================================================ 11 history
section("11. My history", "Opens 'History'; clicks a past check; checks it again or deletes it",
        "GET /api/history, GET /api/history/&lt;id&gt;, DELETE ...", "backend/app/routes/history.py")
p("Every 'Check my farm' made by a logged-in user is saved with a <b>snapshot of the full answer</b> (table "
  "<b>checks</b>). Forecasts change every month, so the user can always see exactly what he was told at that time.")
steps(["<b>List:</b> reads the user's checks, newest first (max 200): date, place, crop, irrigation, level, summary.",
       "<b>Open one:</b> reads the saved snapshot and shows it with the same result card as a new check.",
       "<b>Check again:</b> opens 'Check my farm' with the same inputs and runs request 8 with the latest forecast.",
       "<b>Delete one / Clear history:</b> deletes the user's own rows only (answer 204).",
       "All of it needs login, and a user only ever sees his own history (another user's id gives 404)."])
p("List", H2)
request("history")
answer("history")
p("One saved check (shortened)", H2)
request("history_one")
r = EX["history_one"]["response"]
code("status 200\n" + json.dumps(trim({k: r[k] for k in ["id", "created_at", "crop", "district", "target_month", "level",
                                                          "summary"]} | {"result": {"forecast": r["result"]["forecast"],
                                                                                    "recommendation": r["result"]["recommendation"]}},
                                       max_list=2), ensure_ascii=False, indent=1))

# ================================================================ 12 no request
section("12. Things that need no request", "Switches language, logs out", "(none)",
        "frontend: i18n/index.ts, auth/AuthContext.tsx")
table([["Action", "What happens", "Server?"],
       ["Switch language (English / العربية)".replace("العربية", "Arabic"),
        "The website swaps all texts (en.json / ar.json) and turns the page right-to-left for Arabic. The choice is "
        "remembered in the browser. The AI answer language is sent with the next farm check.", "no"],
       ["Log out", "The website deletes the saved token and the cached farm list, and goes back to the map. The token "
        "simply stops being sent; it also expires after 7 days anyway.", "no"],
       ["Choose a crop, type coordinates, click the map", "Only changes the form on the page until 'Analyze' is clicked.", "no"]],
      [4.5 * cm, W - 6.2 * cm, 1.7 * cm])

# ================================================================ 13 tables + errors
section("13. Summary: database tables and errors", "-", "-", "db/schema.sql")
p("Which request reads or writes which table", H2)
table([["Table", "Filled by", "Read by requests", "Written by requests"],
       ["predictions", "monthly pipeline", "1, 2, 10", "-"],
       ["district_summary", "monthly pipeline", "1, 2, 3", "-"],
       ["monthly_data", "monthly pipeline", "3, 8, 9 (model inputs)", "-"],
       ["similar_seasons", "monthly pipeline", "- (8, 9 run kNN live)", "-"],
       ["points, districts", "monthly pipeline", "2, 3, 8, 9, 10", "-"],
       ["crop_rules", "monthly pipeline (crop_rules.csv)", "1, 8, 10", "-"],
       ["model_metrics", "monthly pipeline", "1, 4", "-"],
       ["users", "-", "6, 7 and every login check", "5"],
       ["farms", "-", "10", "10"],
       ["recommendations (AI cache)", "-", "8", "8"],
       ["checks (history)", "-", "11", "8, 11"]],
      [3.6 * cm, 4 * cm, 4.6 * cm, W - 12.2 * cm])
p("Errors the user can meet", H2)
table([["Code", "Meaning", "Example"],
       ["400", "The request is wrong", "Location outside Lebanon; unknown crop; month '2026-13'; password shorter than 8"],
       ["401", "Not logged in / wrong login", "Analyze without account; wrong password; expired token"],
       ["404", "Not found", "Unknown district or point; month without forecast; another user's farm or history entry"],
       ["409", "Already exists", "Registering with an e-mail that already has an account"],
       ["500", "Unexpected server problem", "Should not happen; the page then shows 'Something went wrong'"]],
      [1.5 * cm, 4.5 * cm, W - 6 * cm])
box("Every error is returned as <font face='Courier'>{\"error\": \"message\"}</font> and the website shows the message "
    "in a red box, so the user always knows what to fix.")

doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.7 * cm,
                        bottomMargin=2 * cm, title="Farm Alert - how each request is handled", author="Farm Alert team")
doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
print("written", OUT)
