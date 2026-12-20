"""Static subpath, no server, then a recovered HTTPS origin."""

import os, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect
from pathlib import Path
import tempfile, shutil

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    shutil.copytree("dist", Path(tmp) / "iter-")
    os.chdir(tmp)
    server = ThreadingHTTPServer(("127.0.0.1", 0), SimpleHTTPRequestHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM") or None)
    root = f"http://127.0.0.1:{server.server_port}/iter-/"
    origin = os.environ["VITE_APP_URL"].rstrip("/")
    for w in [390, 1440]:
        p = browser.new_page(viewport={"width": w, "height": 844})
        online = False
        seen = []

        def intercept(route):
            r = route.request
            if r.url.startswith(root):
                return route.continue_()
            seen.append(r.url)
            if r.url == origin + "/ready" and online:
                return route.fulfill(
                    json={"status": "ready"},
                    headers={"Access-Control-Allow-Origin": "*"},
                )
            if r.url == origin + "/?theme=dark" and online:
                return route.fulfill(body="app")
            route.abort()

        p.route("**/*", intercept)
        p.goto(root)
        expect(p.locator(".hero")).to_be_visible()
        assert not seen
        p.locator('.hero a[href="#/signup"]').click()
        expect(p.locator(".availability")).to_contain_text("временно недоступен")
        assert p.evaluate("document.documentElement.scrollWidth") <= w
        if os.getenv("SNAPS"):
            p.screenshot(path=f"/tmp/pages-{w}.png")
        online = True
        p.get_by_text("Проверить снова").click()
        p.wait_for_url(origin + "/?theme=dark#/signup", timeout=10000)
        assert set(seen) == {origin + "/ready", origin + "/?theme=dark"}
        p.close()
    browser.close()
    server.shutdown()
    server.server_close()
