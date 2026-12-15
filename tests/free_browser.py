"""Run against the isolated 512 MiB test container, never a public deployment."""

from hashlib import sha256
from pathlib import Path
import os, secrets
from playwright.sync_api import sync_playwright, expect

fixture = Path(os.environ["DEMO_FILE"])
assert (
    sha256(fixture.read_bytes()).hexdigest()
    == "84a1a4191302bdd2a3bbb5a727842093744b1fb1a228aeec630369e44b622cb2"
)
origin = "http://localhost:8137"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM") or None)
    page = browser.new_page()
    uploads = []
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on(
        "request", lambda r: uploads.append(r.url) if "/api/upload" in r.url else None
    )
    page.goto(origin + "/#/signup")
    page.locator("[name=name]").fill(secrets.token_hex(7))
    page.locator("[name=password]").fill(secrets.token_hex(12))
    page.get_by_role("button", name="Создать аккаунт").click()
    page.get_by_text("Импорт матчей", exact=True).first.click()
    page.locator("input[type=file]").set_input_files(fixture)
    expect(page.locator("button.row")).to_have_count(10, timeout=180000)
    assert uploads == [origin + "/api/upload?ext=events"]
    page.locator("button.row").filter(has_text="76561197964020430").click()
    expect(page.get_by_role("status")).to_contain_text("Готово", timeout=15000)
    row = page.request.get(origin + "/api/cs2/state").json()["rows"][0]
    assert row["source"] == "browser" and row["metrics"]["ADR"] == 120.7
    assert len(row["rounds"]) == 10 and not errors
    browser.close()
