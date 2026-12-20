"""Client-side edge cases, including legacy content. Intercepts synthetic responses locally."""

from playwright.sync_api import sync_playwright, expect
import os

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM") or None)
    p = browser.new_page(viewport=dict(width=320, height=720))
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))

    def data(route):
        state = route.fetch().json()
        state["chat"] = [
            dict(
                q="Вопрос" * 120,
                answer="## Проверка\n\n"
                + ("длинная строка " * 300)
                + "\n\n**Вывод**\n\n[тест](javascript:void)\n\n<img src='x'>\n\n| Игра | Итог |\n|---|---|\n| CS2 | — |",
            )
        ]
        state["rows"] = [dict(row) for row in state["rows"] * 30]
        for i, row in enumerate(state["rows"]):
            row.update(id=str(i) if i < 299 else "2009", title="ОченьДлинноеИмя" * 8)
        state["rows"][-1]["metrics"]["ADR"] = None
        route.fulfill(json=state)

    p.route("**/api/cs2/state", data)
    root = "http://localhost:3000/"
    p.goto(root + "#/demo/cs2")
    p.wait_for_selector(".overview-stage")
    p.goto(root + "#/app/cs2/coach")
    p.wait_for_selector(".prose table")
    expect(p.locator(".prose img,.prose a")).to_have_count(0)
    assert p.locator(".thread").evaluate("el=>el.scrollHeight>el.clientHeight")
    p.route(
        "**/api/cs2/coach",
        lambda r: r.fulfill(status=503, json={"detail": "Повтори позднее"}),
    )
    p.locator(".composer textarea").fill("ADR")
    p.locator(".composer textarea").press("Enter")
    expect(p.locator(".studio [role=alert]")).to_contain_text("Повтори позднее")
    p.unroute("**/api/cs2/coach")
    p.unroute("**/api/cs2/state")
    p.get_by_text("Повторить запрос", exact=False).click()
    expect(p.locator(".coach-proof")).to_contain_text("ADR")
    p.route("**/api/cs2/state", data)
    for route in ["matches", "match/2009", "coach"]:
        p.goto(root + "#/app/cs2/" + route)
        p.reload()
        p.wait_for_selector(".page-" + route.split("/")[0])
        if route == "matches":
            expect(p.locator(".game-row")).to_have_count(15)
        for width in [320, 390, 768, 1280, 1440, 1920]:
            p.set_viewport_size(dict(width=width, height=820))
            p.wait_for_timeout(120)
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                route,
                width,
            )
    browser.close()
    assert not errors, errors

# Failed background job and retry in a disposable local account.
with sync_playwright() as pw:
    import secrets

    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM") or None)
    p = browser.new_page(viewport=dict(width=320, height=720))
    attempts = []

    def task(route):
        if route.request.method == "POST":
            route.fulfill(json={})
            return
        row = dict(
            id="fixture",
            kind="replay",
            game="cs2",
            status="unavailable",
            error="Запись истекла",
        )
        if attempts:
            row.update(status="queued", error=None)
        route.fulfill(json=dict(tasks=[row], active=int(bool(attempts))))

    def retry(route):
        attempts.append(route.request.method)
        route.fulfill(json={})

    p.route("**/api/sync", task)
    p.route("**/api/sync/fixture/retry", retry)
    p.goto(root + "#/signup")
    p.locator("[name=name]").fill(secrets.token_hex(7))
    p.locator("[name=password]").fill(secrets.token_hex(12))
    p.get_by_role("button", name="Создать аккаунт").click()
    p.locator(".sync-status summary").click()
    expect(p.locator(".sync-status")).to_contain_text("Запись истекла")
    expect(p.locator(".sync-status a")).to_have_attribute("href", "#/app/cs2/upload")
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.locator(".sync-status button").click()
    expect(p.locator(".sync-status")).to_contain_text("В очереди")
    assert attempts == ["POST"]
    browser.close()
