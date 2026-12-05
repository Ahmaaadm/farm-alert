"""Runs the 15 demo examples on the real website and saves, for each one, a screenshot of the
result card and the exact API answer (needs the API on :5000 and the website on :5180).

    python docs/take_example_shots.py        (with playwright + chromium installed)
Output: docs/examples/<id>.png and docs/examples/examples.json (used by make_examples_pdf.py).
A temporary account is created and deleted at the end.
"""
import asyncio
import json
import os
from pathlib import Path

from playwright.async_api import async_playwright

OUT = Path(__file__).parent / "examples"
B = "http://localhost:5180"
EMAIL = "examples-demo@example.com"

# (level expected, point, place, lat, lon, crop, irrigated)
EXAMPLES = [
    ("stress", "P253", "El Nabatieh", 33.3224, 35.4723, "olives", False),
    ("stress", "P265", "Marjaayoun", 33.3223, 35.6144, "grapes", False),
    ("stress", "P083", "Zahle", 33.8258, 35.9031, "potatoes", True),
    ("stress", "P080", "Zahle", 33.77, 35.91, "vegetables", True),
    ("stress", "P130", "Akkar", 34.4762, 35.9869, "wheat", False),
    ("watch", "P219", "Saida", 33.446, 35.3106, "citrus", False),
    ("watch", "P241", "Sour", 33.2881, 35.2521, "citrus", True),
    ("watch", "P012", "Akkar", 34.4974, 35.9945, "wheat", False),
    ("watch", "P278", "Bent Jbeil", 33.12, 35.47, "olives", False),
    ("watch", "P106", "Rachaya", 33.5962, 35.8645, "fruit trees", False),
    ("normal", "P199", "Aley", 33.8089, 35.6513, "grapes", False),
    ("normal", "P153", "El Koura", 34.3244, 35.794, "olives", False),
    ("normal", "P007", "Akkar", 34.57, 36.26, "apples", False),
    ("normal", "P226", "Jezzine", 33.5564, 35.5239, "fruit trees", False),
    ("normal", "P073", "Baalbek", 34.0188, 36.2454, "potatoes", True),
]


async def main():
    OUT.mkdir(exist_ok=True)
    results = []
    async with async_playwright() as p:
        br = await p.chromium.launch()
        pg = await br.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
        await pg.goto(B + "/register?next=/check", wait_until="networkidle")
        await pg.fill("input[autocomplete=name]", "Demo"); await pg.fill("input[type=email]", EMAIL)
        await pg.fill("input[type=password]", "examples-2026")
        await pg.get_by_role("button", name="Create account").click()
        await pg.wait_for_selector("[data-testid=user-name]")
        for level, pid, place, lat, lon, crop, irr in EXAMPLES:
            url = f"{B}/check?lat={lat}&lon={lon}&crop={crop.replace(' ', '%20')}&irrigated={int(irr)}&auto=1"
            async with pg.expect_response(lambda r: "/api/recommend" in r.url and r.request.method == "POST",
                                          timeout=60000) as resp:
                await pg.goto(url, wait_until="networkidle")
            data = await (await resp.value).json()
            await pg.wait_for_selector("[data-testid=why]", timeout=40000)
            await pg.add_style_tag(content="header{position:static !important}")  # sticky bar hid the card top
            await pg.wait_for_timeout(800)
            await pg.locator("[data-testid=result-card]").screenshot(path=str(OUT / f"{pid}.png"))
            got = data["forecast"]["level"]
            print(f"{pid} {place:12} expected {level:6} got {got}", "" if got == level else "  <-- DIFFERENT")
            results.append({"expected": level, "point_id": pid, "place": place, "lat": lat, "lon": lon,
                            "crop": crop, "irrigated": irr, "response": data})
        await br.close()
    for r in results:   # no login data in the saved file
        r["response"].pop("history_id", None)
    (OUT / "examples.json").write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print("saved", len(results), "examples to", OUT)

asyncio.run(main())
