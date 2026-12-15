"""Run after starting Vite and FastAPI. LIVE=1 includes external data and CS2."""

import os, secrets, time
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    b = pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM") or None, args=["--no-sandbox"]
    )
    errors = []
    for w in [1440, 390, 768, 1280]:
        p = b.new_page(viewport=dict(width=w, height=900 if w > 850 else 844))
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on(
            "response",
            lambda r: (
                print(r.status, r.url.split("?")[0], flush=True)
                if r.status >= 400
                else None
            ),
        )
        p.on("console", lambda e: errors.append(e.text) if e.type == "error" else None)
        p.set_default_timeout(7000)
        p.goto("http://localhost:3000/")

        def click(t):
            p.get_by_text(t, exact=True).first.click()

        def check():
            p.wait_for_timeout(120)
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                w,
                p.url,
            )

        p.wait_for_selector("h1")
        check()
        print(
            w,
            p.evaluate("performance.getEntriesByType('navigation')[0].loadEventEnd"),
            flush=True,
        )
        if os.getenv("SNAPS"):
            p.locator(".coach").scroll_into_view_if_needed()
            p.wait_for_timeout(450)
            p.evaluate('window.scrollTo({top:0,behavior:"instant"})')
            p.screenshot(path=f"/tmp/view{w}.png", full_page=True)
        click("Смотреть демо")
        p.wait_for_selector(".chart")
        check()
        if os.getenv("SNAPS"):
            p.screenshot(path=f"/tmp/dash{w}.png")
        for name in [
            "Профиль",
            "Матчи",
            "Player DNA",
            "Карта ошибок",
            "Прогресс",
            "Настройки",
            "Тренировки",
        ]:
            p.locator("aside").get_by_text(name, exact=True).click()
            expect(p.locator("h1")).to_have_text(name)
            check()
        click("Начать тренировку")
        for i in range(5):
            expect(p.locator("h3").first).to_contain_text(f"{i}/5")
            click("Добавить демо-матч")
        expect(p.locator(".row").last).to_contain_text("цель")
        click("Dota 2")
        click("Матчи")
        p.locator(".match").first.click()
        click("Спросить тренера")
        p.locator("textarea").fill("GPM")
        click("Отправить")
        expect(p.locator(".message p").first).to_contain_text("GPM")
        check()
        p.close()
    if os.getenv("LIVE"):
        p = b.new_page()
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on(
            "response",
            lambda r: (
                print(r.status, r.url.split("?")[0], flush=True)
                if r.status >= 400
                else None
            ),
        )
        p.goto("http://localhost:3000/#/signup")
        p.locator("[name=name]").fill(secrets.token_hex(7))
        p.locator("[name=password]").fill(secrets.token_hex(12))
        click("Создать аккаунт")
        click("Импорт матчей")
        p.locator("input[type=file]").set_input_files(os.environ["DEMO_FILE"])
        p.locator(".row").first.click(timeout=65000)
        expect(p.get_by_role("status")).to_contain_text("Готово")
        click("Матчи")
        p.locator(".match").first.click()
        expect(p.locator(".metrics")).to_contain_text("ADR")
        click("Dota 2")
        click("Импорт матчей")
        p.locator("[name=uid]").fill("70388657")
        click("Импортировать")
        expect(p.get_by_role("status")).to_contain_text("Готово", timeout=65000)
        click("Матчи")
        p.locator(".match").first.click()
        click("Загрузить детали")
        expect(p.get_by_text("Получаем…")).to_have_count(0, timeout=30000)
        assert not p.locator("[role=alert]").count()
    assert not errors, errors
    print("Browser checks passed")
