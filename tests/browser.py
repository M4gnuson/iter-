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
        p.locator(".theme").click()
        expect(p.locator(".night")).to_have_count(0)
        p.locator(".theme").click()
        p.locator(".shortcuts button").first.click()
        click("К тренировке")
        expect(p.locator(".explain")).to_contain_text("21.09%")
        click("Проверить итог")
        expect(p.locator(".explain")).to_contain_text("7.27%")
        p.get_by_label("Свернуть").click()
        expect(p.locator(".window-body")).to_have_count(0)
        p.get_by_label("Развернуть").click()
        p.locator("#games").get_by_text("Dota 2").click()
        expect(p.locator(".badge-main")).to_contain_text("GPM")
        p.locator(".intro").get_by_text("Смотреть демо").click()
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
            if name == "Прогресс":
                expect(p.locator(".traces")).to_be_visible()
                p.locator(".axes button").nth(1).click()
                if os.getenv("SNAPS"):
                    p.locator(".evolution").screenshot(path=f"/tmp/evolution{w}.png")
                p.get_by_label("Сравнить периоды").select_option("custom")
                check()
                p.get_by_label("Сравнить периоды").select_option("30")
                expect(p.locator(".evolution")).to_contain_text("Недостаточно данных")
            if name == "Профиль":
                with p.expect_download() as downloaded:
                    click("Скачать PNG")
                data = downloaded.value.path().read_bytes()
                assert data[:8] == b"\x89PNG\r\n\x1a\n"
                assert int.from_bytes(data[16:20], "big") == 1200
                if os.getenv("SNAPS"):
                    downloaded.value.save_as(f"/tmp/pass{w}.png")
                    p.screenshot(path=f"/tmp/profile{w}.png")
        click("Начать тренировку")
        for i in range(5):
            expect(p.locator("h3").first).to_contain_text(f"{i}/5")
            click("Добавить демо-матч")
        expect(p.locator(".row").last).to_contain_text("цель")
        click("Dota 2")
        click("Матчи")
        p.locator(".match").first.click()
        p.locator(".journal summary").click()
        p.locator("[name=success]").fill("Собрались вовремя")
        p.locator(".journal fieldset button").nth(3).click()
        click("Сохранить")
        expect(p.locator(".journal [role=status]")).to_have_text("Сохранено")
        p.reload()
        p.locator(".journal summary").click()
        expect(p.locator("[name=success]")).to_have_value("Собрались вовремя")
        expect(p.locator(".journal fieldset [aria-pressed=true]")).to_have_text("4")
        p.once("dialog", lambda d: d.accept())
        click("Удалить")
        expect(p.locator(".journal [role=status]")).to_have_text("Запись удалена")
        click("Спросить тренера")
        p.get_by_placeholder("Что с моим GPM?").fill("GPM")
        click("Отправить")
        expect(p.locator(".message p").first).to_contain_text("GPM")
        click("Сравни последние пять матчей")
        if not p.locator(".composer textarea").input_value():
            raise AssertionError("prompt not copied")
        click("Отправить")
        expect(p.locator(".message tbody tr")).to_have_count(5)
        p.reload()
        expect(p.locator(".message tbody tr")).to_have_count(5)
        p.locator(".proof-links summary").last.click()
        expect(p.locator(".proof-links").last.locator("a")).to_have_count(5)
        p.locator(".proof-links").last.locator("a").first.click()
        p.wait_for_selector(".report-cover")
        check()
        p.close()
    for w in (1440, 390):
        p = b.new_page(viewport=dict(width=w, height=900))
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto("http://localhost:3000/#/login")
        p.wait_for_selector(".steam")
        p.evaluate("document.fonts.ready")
        if os.getenv("SNAPS"):
            p.screenshot(path=f"/tmp/login{w}.png")
        p.get_by_role("link", name="Создать аккаунт").click()
        expect(p.locator("h2")).to_contain_text("Регистрация")
        pw1 = secrets.token_hex(12)
        p.locator("[name=name]").fill(secrets.token_hex(7))
        p.locator("[name=password]").fill(pw1)
        with p.expect_response("**/api/signup") as reg:
            p.get_by_role("button", name="Создать аккаунт").click()
        assert reg.value.ok
        click("Подключения")
        p.wait_for_selector(".discipline")
        p.wait_for_timeout(350)
        check()
        if os.getenv("SNAPS"):
            p.screenshot(path=f"/tmp/hub{w}.png")
        click("Counter-Strike 2")
        click("Ручной импорт ↗")
        expect(p.locator("h1")).to_have_text("Импорт матчей")
        click("Настройки")
        click("Проверить API")
        expect(p.get_by_text("Groq", exact=False)).to_be_visible()
        click("Управление аккаунтом")
        p.get_by_label("Пароль ITER").fill(pw1)
        p.once("dialog", lambda d: d.accept())
        click("Удалить аккаунт")
        expect(p.locator(".hero")).to_be_visible()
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
        expect(p.locator(".story")).to_be_visible()
        p.get_by_label("Следующий эпизод").click()
        if os.getenv("SNAPS"):
            p.locator(".story").screenshot(path="/tmp/story.png")
        click("К раунду ↓")
        assert p.evaluate("document.activeElement.id.startsWith('round-')")
        p.locator(".lab .switch button").last.click()
        expect(p.locator(".lab section").first).to_contain_text("ADR")
        p.locator(".lab nav button").first.click()
        assert p.evaluate("document.activeElement.id.startsWith('round-')")
        if os.getenv("OBSIDIAN"):
            p.screenshot(path=os.environ["OBSIDIAN"] + "/replay.png", full_page=True)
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
        if os.getenv("OBSIDIAN"):
            p.screenshot(path=os.environ["OBSIDIAN"] + "/opendota.png", full_page=True)
    assert not errors, errors
    print("Browser checks passed")
