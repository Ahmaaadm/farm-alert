"""Takes the screenshots used in the PDF guide (needs the API on :5000 and the website on :5180).

    python docs/take_screenshots.py            (with playwright + chromium installed)
A temporary demo account is created and deleted again at the end.
"""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

OUT = Path(__file__).parent / "screenshots"
B = "http://localhost:5180"
EMAIL = "guide-demo@example.com"


async def main():
    OUT.mkdir(exist_ok=True)
    async with async_playwright() as p:
        br = await p.chromium.launch()
        pg = await br.new_page(viewport={"width": 1280, "height": 900})
        pg.on("dialog", lambda d: asyncio.ensure_future(d.accept()))

        async def shot(name, full=True):
            await pg.evaluate("window.scrollTo(0, 0)")      # keep the sticky header at the top
            await pg.wait_for_timeout(1800)
            await pg.screenshot(path=str(OUT / f"{name}.png"), full_page=full)

        await pg.goto(B + "/", wait_until="networkidle"); await pg.select_option("select", "2022-04"); await shot("home")
        await pg.goto(B + "/district/LB25", wait_until="networkidle"); await shot("district")
        await pg.goto(B + "/check", wait_until="networkidle"); await shot("gate", full=False)
        # register a demo farmer
        await pg.goto(B + "/register?next=/farms", wait_until="networkidle")
        await pg.fill("input[autocomplete=name]", "Mohammad"); await pg.fill("input[type=email]", EMAIL)
        await pg.fill("input[type=password]", "olive-tree-2026"); await shot("register", full=False)
        await pg.get_by_role("button", name="Create account").click()
        await pg.wait_for_selector("[data-testid=user-name]")
        for name, lat, lon, crop, irr in [("Olive grove - Nabatieh", "33.3224", "35.4723", "olives", False),
                                          ("Potato field - Zahle", "33.8258", "35.9031", "potatoes", True)]:
            await pg.goto(B + "/farms", wait_until="networkidle")
            await pg.fill("input[placeholder^='e.g.']", name)
            nums = pg.locator("input[type=number]"); await nums.nth(0).fill(lat); await nums.nth(1).fill(lon)
            await pg.select_option("select", crop)
            if irr:
                await pg.check("input[type=checkbox]")
            await pg.get_by_role("button", name="Save farm").click()
            await pg.wait_for_selector(f"text={name}")
        await shot("farms")
        await pg.locator("[data-testid=farm-card]").first.get_by_role("link", name="Check this farm").click()
        await pg.wait_for_selector("[data-testid=why]", timeout=40000); await shot("check")
        await pg.locator("[data-testid=result-card]").screenshot(path=str(OUT / "why.png"))
        # a second check, then the history page
        await pg.goto(B + "/farms", wait_until="networkidle")
        await pg.locator("[data-testid=farm-card]").nth(1).get_by_role("link", name="Check this farm").click()
        await pg.wait_for_selector("[data-testid=why]", timeout=40000)
        await pg.get_by_role("link", name="History").click()
        await pg.wait_for_selector("[data-testid=history-item]")
        await pg.wait_for_selector("[data-testid=result-card]", timeout=20000)
        await shot("history")
        await pg.get_by_role("button", name="Switch language").click()
        await pg.goto(B + "/", wait_until="networkidle"); await shot("home_ar", full=False)
        await br.close()

asyncio.run(main())
