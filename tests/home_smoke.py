"""Integration check for a clean, disposable compose.home stack only."""

import http.cookiejar
import json
import secrets
import time
from pathlib import Path
from urllib.request import build_opener, HTTPCookieProcessor, Request
from urllib.error import HTTPError

opener = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
origin = "http://localhost:8100"


def api(path, body=None):
    raw = isinstance(body, bytes)
    req = Request(
        origin + "/api/" + path,
        data=body if raw or body is None else json.dumps(body).encode(),
        headers={
            "Origin": origin,
            "Content-Type": "application/octet-stream" if raw else "application/json",
        },
    )
    with opener.open(req, timeout=60) as response:
        return json.load(response)


try:
    opener.open(
        Request(origin + "/ready", headers={"Host": "invalid.example"}), timeout=5
    )
    raise AssertionError("Unexpected Host accepted")
except HTTPError as e:
    assert e.code == 400
api("signup", dict(name=secrets.token_hex(7), password=secrets.token_hex(14)))
job = api("upload?ext=dem", Path("/tmp/test.dem").read_bytes())
for attempt in range(110):
    status = api("jobs/" + job)
    if status["status"] != "processing":
        break
    time.sleep(2)
assert status["status"] == "ready" and len(status["players"]) == 10
api("jobs/" + job + "?uid=76561197964020430", {})
row = api("cs2/state")["rows"][0]
assert row["source"] == "dem" and row["metrics"]["ADR"] == 120.7
