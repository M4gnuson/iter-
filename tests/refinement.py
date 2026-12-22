"""Visual matrix. Run with an isolated development DB and Chromium, never production."""

import os
import secrets
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

root = "http://localhost:3000/"
out = Path(os.getenv("SHOTS", "/tmp/iter-shots"))
sizes = [(1440, 900), (390, 844), (320, 720), (768, 1024), (1280, 720), (1920, 1080)]
errors = []
with sync_playwright() as pw:
    b = pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM") or None, args=["--no-sandbox"]
    )
    p = b.new_page(reduced_motion="reduce")
    p.set_default_timeout(10000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    def capture(name):
        p.evaluate("document.fonts.ready")
        p.evaluate(
            """async()=>{await Promise.all([...document.images].map(img=>{img.loading="eager";return img.decode()}))}"""
        )
        for theme in ("light", "dark"):
            folder = out / theme
            folder.mkdir(parents=True, exist_ok=True)
            p.evaluate(
                "detail=>window.dispatchEvent(new CustomEvent('iter-set-theme',{detail}))",
                theme,
            )
            for w, h in sizes:
                p.set_viewport_size(dict(width=w, height=h))
                p.evaluate("""() => {
                scrollTo({top:0,behavior:'instant'})
                const node=document.querySelector('aside [aria-current]')
                if (node)node.parentElement.scrollLeft=node.offsetLeft-node.parentElement.clientWidth/2+node.offsetWidth/2
                const log=document.querySelector('.thread')
                if(log) log.scrollTop=0
                }""")
                p.wait_for_timeout(70)
                width = p.evaluate("document.documentElement.scrollWidth")
                if width > w:
                    errors.append(
                        [
                            name,
                            theme,
                            w,
                            width,
                            p.evaluate(
                                """() => [...document.querySelectorAll('main *')].filter(e=>e.getBoundingClientRect().right>innerWidth&&!e.closest('aside')).slice(0,4).map(e=>[e.tagName,e.className?.baseVal||String(e.className)])"""
                            ),
                        ]
                    )
                    print(errors[-1])
                if w in [1440, 390] or os.getenv("ALL_SHOTS"):
                    p.screenshot(
                        path=folder / f"{name}-{w}.png",
                        full_page=w in [1440, 390],
                        animations="disabled",
                    )
        print(name, flush=True)

    def go(route):
        p.goto(root + "#/app/" + route)
        p.wait_for_selector(".page-" + route.split("/")[1])
        p.wait_for_timeout(230)

    p.goto(root + "?theme=system#/login")
    p.wait_for_selector(".auth")
    p.emulate_media(color_scheme="dark")
    expect(p.locator("html")).to_have_attribute("data-theme", "dark")
    p.emulate_media(color_scheme="light")
    expect(p.locator("html")).to_have_attribute("data-theme", "light")
    p.reload()
    expect(p.locator("html")).to_have_attribute("data-mode", "system")
    capture("login")
    p.goto(root + "#/")
    p.wait_for_selector(".hero")
    capture("landing")
    p.goto(root + "#/demo/cs2")
    p.wait_for_selector(".overview-stage")
    for route in [
        "overview",
        "profile",
        "matches",
        "dna",
        "errors",
        "training",
        "progress",
        "coach",
        "upload",
        "settings",
        "match/2008",
    ]:
        go("cs2/" + route)
        if route == "coach":
            p.wait_for_selector(".composer")
            p.locator(".composer textarea").fill("Как изменился ADR?")
            p.locator(".composer button").click()
            expect(p.locator(".coach-proof")).to_contain_text("ADR")
            p.reload()
            p.wait_for_selector(".coach-proof")
        if route == "dna":
            p.locator(".dna-stage button").last.click()
            p.locator(".layers button").nth(2).click()
            expect(p.locator(".dna-stage small")).to_contain_text("KAST%")
            p.locator(".dna-stage button").first.click()
        if route == "training":
            p.get_by_text("Начать тренировку", exact=True).first.click()
            p.wait_for_selector(".aim")
        capture(route.split("/")[0])
    go("dota/match/1009")
    p.wait_for_selector(".report-cover")
    capture("dota")
    go("dota/overview")
    capture("dota-overview")
    p.goto(root + "#/signup")
    p.wait_for_selector(".auth")
    capture("signup")
    p.locator("[name=name]").fill("pilot_" + secrets.token_hex(2))
    p.locator("[name=password]").fill(secrets.token_hex(12))
    p.get_by_role("button", name="Создать аккаунт").click()
    p.wait_for_selector(".empty")
    capture("empty")
    go("cs2/connections")
    p.wait_for_selector(".discipline")
    capture("connections")
    for route in ["upload", "settings", "coach"]:
        go("cs2/" + route)
        capture("account-" + route)
    b.close()
assert not errors, errors
