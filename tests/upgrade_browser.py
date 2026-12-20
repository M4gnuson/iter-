"""Only the throwaway PostgreSQL CI checkout created in upgrade.yml."""

from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.goto("http://localhost:8100/#/login")
    page.locator("[name=name]").fill("migration-test")
    page.locator("[name=password]").fill("only-in-disposable-ci")
    page.locator(".auth form .hot").click()
    page.wait_for_selector(".overview-stage")
    for game in ("cs2", "dota"):
        base = "http://localhost:8100/#/app/" + game + "/"
        page.goto(base + "matches")
        expect(page.locator(".game-row")).to_have_count(10)
        page.goto(base + "training")
        expect(page.locator(".aim")).to_be_visible()
        page.goto(base + "coach")
        expect(page.locator(".message")).to_contain_text("legacy reply")
        page.goto(base + "dna")
        expect(page.locator(".dna-stage svg.print")).to_be_visible()
        notes = page.request.get("http://localhost:8100/api/" + game + "/state").json()[
            "notes"
        ]
        page.goto(base + "match/" + next(iter(notes)))
        page.locator(".journal summary").click()
        expect(page.locator("[name=focus]")).to_have_value("saved")
    browser.close()
