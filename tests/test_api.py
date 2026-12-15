import os, tempfile, unittest, time, json, secrets
from unittest.mock import patch
from pathlib import Path

directory = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE_URL="sqlite:///" + directory.name + "/test.db",
    CROSS_SITE="0",
    PRODUCTION="0",
    CLI_ONLY="0",
)
from alembic.config import Config
from alembic import command

command.upgrade(Config("alembic.ini"), "head")
from fastapi.testclient import TestClient
from backend.main import app, limits
from backend.engine import demo, dota, games
from backend.replay import ratio


class Tests(unittest.TestCase):
    def setUp(self):
        limits.clear()
        self.c = TestClient(app)
        self.credentials = dict(
            name=secrets.token_hex(7), password=secrets.token_hex(12)
        )
        self.assertEqual(
            self.c.post("/api/signup", json=self.credentials).status_code, 200
        )

    def assertion(self, uid, client=None, purpose="link", **changes):
        from backend import steam
        from urllib.parse import urlsplit, parse_qs, urlencode

        start = (client or self.c).post("/api/steam/start?purpose=" + purpose, json={})
        target = parse_qs(urlsplit(start.json()["url"]).query)["openid.return_to"][0]
        identity = "https://steamcommunity.com/openid/id/" + uid
        fields = dict(
            ns=steam.NS,
            mode="id_res",
            op_endpoint=steam.ENDPOINT,
            identity=identity,
            claimed_id=identity,
            return_to=target,
            response_nonce=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            + secrets.token_hex(4),
            assoc_handle="handle",
            signed="op_endpoint,claimed_id,identity,return_to,response_nonce,assoc_handle",
            sig="abc",
        )
        fields.update(changes)
        return (
            "/api/steam/callback?"
            + urlsplit(target).query
            + "&"
            + urlencode({"openid." + k: v for k, v in fields.items()})
        )

    def callback(self, url, client=None, valid=True):
        import httpx

        with (
            patch(
                "backend.steam.httpx.post",
                return_value=httpx.Response(200, text="is_valid:" + str(valid).lower()),
            ),
            patch.dict(os.environ, STEAM_API_KEY=""),
        ):
            return (
                (client or self.c).get(url, follow_redirects=False).headers["location"]
            )

    def test_steam(self):
        uid = "76561197960265739"
        for changes in (
            dict(identity="https://evil.invalid"),
            dict(op_endpoint="https://example.invalid"),
            dict(return_to="wrong"),
            dict(signed="claimed_id"),
            dict(response_nonce="2000-01-01T00:00:00Z1"),
        ):
            self.assertIn("400", self.callback(self.assertion(uid, **changes)))
        self.assertIn("400", self.callback(self.assertion(uid), valid=False))
        nonce = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "fixed"
        original = self.c.cookies.get("iter")
        url = self.assertion(uid, response_nonce=nonce)
        self.assertIn("400", self.callback(url, TestClient(app)))
        self.assertIn("welcome", self.callback(url))
        self.assertNotEqual(original, self.c.cookies.get("iter"))
        self.assertIn("400", self.callback(url))
        self.assertIn("409", self.callback(self.assertion(uid, response_nonce=nonce)))
        other = TestClient(app)
        other.post(
            "/api/signup", json=dict(self.credentials, name=secrets.token_hex(5))
        )
        self.assertIn("409", self.callback(self.assertion(uid, other), other))
        self.assertEqual(
            self.c.post("/api/account/unlink", json=self.credentials).status_code, 200
        )
        self.assertIsNone(self.c.get("/api/connections").json()["steam"])

    def test_steam_registration(self):
        other = TestClient(app)
        uid = "76561197960265740"
        self.assertIn(
            "welcome", self.callback(self.assertion(uid, other, "login"), other)
        )
        self.assertFalse(other.get("/api/connections").json()["local"])
        self.assertEqual(
            other.post(
                "/api/local", json=dict(self.credentials, name=secrets.token_hex(6))
            ).status_code,
            200,
        )
        self.assertEqual(
            other.post("/api/account/delete", json=self.credentials).status_code, 200
        )
        self.assertEqual(other.get("/api/connections").status_code, 401)

    def test_sessions(self):
        other = TestClient(app)
        other.post("/api/login", json=self.credentials)
        ref = next(
            t["ref"]
            for t in self.c.get("/api/connections").json()["sessions"]
            if not t["current"]
        )
        self.assertEqual(
            self.c.post("/api/sessions/revoke?ref=" + ref).status_code, 200
        )
        self.assertEqual(other.get("/api/cs2/state").status_code, 401)
        self.assertEqual(self.c.get("/ready").status_code, 200)

    def test_incremental(self):
        self.callback(self.assertion("76561197960265741"))
        with patch(
            "backend.remote.page",
            return_value=("Player", [demo("dota", i, i) for i in range(20)]),
        ) as f:
            path = "/api/connections/dota"
            first = self.c.post(path, json={"initial": True}).json()
            f.assert_called_once_with("13", 0)
            self.assertEqual((first["added"], first["more"]), (20, True))
            second = self.c.post(path, json={}).json()
            self.assertEqual((second["added"], second["more"]), (0, False))

    def test_codes(self):
        import httpx
        from backend.db import Steam, Session
        from cryptography.fernet import Fernet

        uid = "76561197960265742"
        self.callback(self.assertion(uid))
        path = "/api/connections/cs2"
        setup = dict(auth="test-private-code", code="CSGO" + "-ABCDE" * 5)
        code = "CSGO" + "-EFGHI" * 5
        with (
            patch.dict(
                os.environ,
                STEAM_API_KEY="abc",
                STEAM_ENCRYPTION_KEY=Fernet.generate_key().decode(),
            ),
            patch("backend.steam.httpx.get") as get,
            patch("backend.steam.time.sleep"),
        ):
            get.return_value = httpx.Response(403)
            self.assertEqual(self.c.post(path, json=setup).status_code, 403)
            get.return_value = httpx.Response(429)
            self.assertEqual(self.c.post(path, json=setup).status_code, 429)
            get.return_value = httpx.Response(
                200, json=dict(result=dict(nextcode=code))
            )
            self.assertEqual(self.c.post(path, json=setup).json(), dict(added=1))
            self.assertEqual(get.call_args.kwargs["params"]["knowncode"], code)
            with Session() as s:
                self.assertNotIn(setup["auth"], s.get(Steam, uid).codes)
            self.assertNotIn(code, self.c.get("/api/connections").text)
            get.return_value = httpx.Response(202)
            self.assertEqual(self.c.post(path, json=setup).json(), dict(added=0))
            self.c.post(path + "/stop")
            with Session() as s:
                self.assertIsNone(s.get(Steam, uid).codes)

    def test_scoped_upload(self):
        uid = "76561197960265749"
        self.callback(self.assertion(uid))
        ticket = self.c.post("/api/connect/token").json()["ticket"]
        client = TestClient(app, headers={"Authorization": "Connect " + ticket})
        self.assertEqual(client.get("/api/cs2/state").status_code, 401)
        body = dict(
            version=1,
            id="a" * 64,
            map="de_mirage",
            players={
                uid: dict(
                    name="test", metrics={"ADR": 80}, rounds=[], weapons={}, win=None
                )
            },
        )
        self.assertEqual(client.post("/api/connect/import", json=body).status_code, 200)
        self.assertEqual(client.post("/api/connect/import", json=body).status_code, 403)
        self.assertEqual(len(self.c.get("/api/cs2/state").json()["rows"]), 1)

    def test_context(self):
        a = games["cs2"]
        rows = [demo("cs2", i, i) for i in range(10)]
        for r in rows[5:]:
            r["mode"] = "different"
        self.assertFalse(a.report(rows)["errors"])
        p = a.start(rows, "FD%", 10)
        self.assertEqual(p["length"], 7)
        self.assertEqual(a.progress(p, rows + [demo("cs2", 11, 11)])["count"], 0)
        for r in rows:
            r.update(mode="CS2", title="Mirage")
            r["metrics"]["ADR"] = 80
        rows[-1]["metrics"]["ADR"] = 0
        self.assertNotIn("ADR", [x["key"] for x in a.report(rows)["errors"]])

    def test_stories(self):
        from backend.stories import stories

        self.assertEqual(stories({}), [])
        row = dict(
            rounds=[dict(round=1, K=3, FK=1, won=1), dict(round=2, K=1, won=0, FD=1)]
        )
        events = stories(row)
        self.assertIn("Максимум", events[0]["title"])
        self.assertIn("1:1", events[1]["detail"])
        self.assertEqual(
            [
                x["at"]
                for x in stories(
                    dict(gold=[25, 30, 250], items=[(90, "boots"), (130, "stick")])
                )
            ],
            [90, 120],
        )
        self.assertEqual(self.c.get("/api/cs2/stories/other").status_code, 404)

    def test_auth(self):
        self.c.post("/api/logout")
        self.assertEqual(self.c.get("/api/cs2/state").status_code, 401)
        self.assertEqual(
            self.c.post("/api/login", json=self.credentials).status_code, 200
        )
        self.assertEqual(
            self.c.post(
                "/api/demo", headers={"Origin": "https://elsewhere.test"}
            ).status_code,
            403,
        )

    def test_metrics(self):
        self.assertIsNone(ratio(1, 0))
        self.assertEqual(ratio(10, 40, 100), 25)
        r = dota(
            dict(
                match_id=1,
                start_time=1,
                duration=1200,
                player_slot=128,
                radiant_win=True,
                kills=2,
                assists=7,
                deaths=0,
            ),
            "Zeus",
            {"dire_score": 12},
        )
        self.assertEqual(r["metrics"]["KDA"], 9)
        self.assertEqual(r["metrics"]["KP%"], 75)
        self.assertIsNone(r["metrics"]["GPM"])
        self.assertFalse(r["win"])

    def test_training(self):
        for g, a in games.items():
            rs = [demo(g, i, i) for i in range(10)]
            self.assertFalse(a.report(rs[:5])["errors"])
            k = a.report(rs)["errors"][0]["key"]
            plan = a.start(rs, k, 10)
            self.assertEqual(a.progress(plan, rs)["count"], 0)
            for i in range(10, 15):
                rs.append(demo(g, i, i))
            self.assertEqual(a.progress(plan, rs)["count"], 5)
            for item in rs[-5:]:
                item["metrics"][a.guard] = 0
            self.assertIn("Изменить", a.progress(plan, rs)["status"])

    def test_demo(self):
        self.c.post("/api/demo")
        self.c.post("/api/cs2/plan", params={"key": "FD%"})
        for _ in range(5):
            self.c.post("/api/cs2/next")
        self.assertEqual(self.c.get("/api/cs2/state").json()["plans"][0]["count"], 5)
        self.assertEqual(len(self.c.get("/api/dota/state").json()["rows"]), 10)
        self.assertEqual(
            self.c.post("/api/upload?ext=dem", content=b"fake").status_code, 403
        )
        self.assertIn("ADR", self.c.post("/api/cs2/coach", json={"q": "ADR"}).text)

    @patch("backend.remote.fetch")
    def test_history(self, fetch):
        def data(path, _):
            if path == "heroes":
                return [dict(id=2, localized_name="Axe")]
            if path.endswith("recentMatches"):
                return [
                    dict(
                        match_id=33,
                        hero_id=2,
                        start_time=1,
                        duration=1200,
                        player_slot=1,
                    )
                ]
            return dict(profile=dict(personaname="Alex"))

        fetch.side_effect = data
        for _ in range(2):
            self.assertEqual(
                self.c.post("/api/dota/import?uid=76561197960265729").json()["count"], 1
            )
        self.assertEqual(self.c.get("/api/dota/state").json()["account"]["uid"], "1")
        self.assertEqual(self.c.post("/api/dota/import?uid=2").status_code, 409)

    def upload(self, ext, blob):
        jid = self.c.post("/api/upload?ext=" + ext, content=blob).json()
        url = "/api/jobs/" + jid
        for _ in range(300):
            res = self.c.get(url).json()
            if res["status"] != "processing":
                return url, res
            time.sleep(0.2)
        self.fail("worker timeout")

    def test_bad(self):
        self.assertEqual(self.upload("dem.gz", b"invalid")[1]["status"], "failed")

    def test_access(self):
        data = dict(
            version=1,
            id="a" * 64,
            map="Mirage",
            players={
                "123": dict(
                    name="Tester", metrics={"ADR": 25}, rounds=[], weapons={}, win=True
                )
            },
        )
        blob = json.dumps(data).encode()
        url, j = self.upload("json", blob)
        self.assertEqual(j["status"], "ready")
        self.assertEqual(self.upload("json", blob)[0], url)
        other = TestClient(app)
        other.post("/api/demo")
        self.assertEqual(other.get(url).status_code, 404)
        self.assertEqual(other.post(url + "?uid=123").status_code, 404)
        self.assertEqual(self.c.post(url + "?uid=123").status_code, 200)
        self.assertEqual(self.c.post(url + "?uid=123").status_code, 409)

    @unittest.skipUnless(os.getenv("DEMO_FILE"), "needs demoparser test_demo.dem")
    def test_real(self):
        import gzip, bz2

        raw = Path(os.environ["DEMO_FILE"]).read_bytes()
        for ext, data in [
            ("dem", raw),
            ("dem.gz", gzip.compress(raw, 1)),
            ("dem.bz2", bz2.compress(raw)),
        ]:
            url, j = self.upload(ext, data)
            self.assertEqual(len(j["players"]), 10)
            self.assertEqual(
                self.c.post(url + "?uid=76561197964020430").status_code,
                200 if ext == "dem" else 409,
            )
        row = self.c.get("/api/cs2/state").json()["rows"][0]
        self.assertEqual(row["metrics"]["ADR"], 119.7)
        self.assertEqual(len(row["rounds"]), 10)

    def test_provider(self):
        import httpx
        from backend import remote

        client = httpx.AsyncClient

        def respond(req):
            payload = json.loads(req.content)
            self.assertTrue(payload["stream"])
            self.assertEqual(payload["model"], "openai/gpt-oss-20b")
            self.assertNotIn(self.credentials["name"], req.content.decode())
            return httpx.Response(
                200,
                text='data: {"choices":[{"delta":{"content":"Готово"}}]}\n\ndata: [DONE]\n\n',
            )

        with (
            patch.dict(
                os.environ,
                {"GROQ_API_KEY": "fixture", "LLM_MODEL": "openai/gpt-oss-20b"},
            ),
            patch.object(
                remote.httpx,
                "AsyncClient",
                lambda **opts: client(**opts, transport=httpx.MockTransport(respond)),
            ),
        ):
            self.assertEqual(
                self.c.post("/api/cs2/coach", json={"q": "Статистика"}).text, "Готово"
            )
            self.assertEqual(
                self.c.get("/api/cs2/state").json()["chat"][0]["answer"], "Готово"
            )

    def test_journal(self):
        self.c.post("/api/demo")
        path = "/api/cs2/journal/2001"
        note = dict(success="Размен", challenge="Связь", focus="Инициатива", rating=4)
        self.assertEqual(self.c.post(path, json=note).status_code, 200)
        self.assertEqual(self.c.get("/api/cs2/state").json()["notes"]["2001"], note)
        self.assertEqual(self.c.post(path, json={**note, "rating": 6}).status_code, 422)
        self.assertEqual(
            self.c.post("/api/dota/journal/2001", json=note).status_code, 404
        )
        other = TestClient(app)
        other.post("/api/demo")
        self.assertEqual(other.get("/api/cs2/state").json()["notes"], {})
        other.post(path, json={**note, "rating": 2})
        self.assertEqual(self.c.get("/api/cs2/state").json()["notes"]["2001"], note)
        self.c.post(path, json=dict(success="", challenge="", focus="", rating=None))
        self.assertEqual(self.c.get("/api/cs2/state").json()["notes"], {})

    def test_sample(self):
        from backend.sample import example

        samples = json.loads(Path("src/sample.json").read_text(encoding="utf-8"))
        self.assertEqual(samples, {g: example(g) for g in games})

    @patch("backend.remote.fetch")
    def test_journal_consent(self, fetch):
        fetch.side_effect = [
            {"profile": {"personaname": "Alex"}},
            [dict(match_id=12, hero_id=1, start_time=1, duration=1200, player_slot=1)],
            [],
        ]
        self.assertEqual(self.c.post("/api/dota/import?uid=1").status_code, 200)
        note = dict(success="private", challenge="", focus="", rating=4)
        self.c.post("/api/dota/journal/12", json=note)
        contexts = []

        async def provider(context, q):
            contexts.append(context)
            yield "private" if "untrusted_player_note" in context else "ok"

        with (
            patch("backend.remote.enabled", return_value=True),
            patch("backend.remote.provider", provider),
        ):
            for consent in [False, True, False]:
                self.c.post(
                    "/api/dota/coach",
                    json={"q": "test", "mid": "12", "include_note": consent},
                )
        self.assertNotIn("private", json.dumps(contexts[0]))
        self.assertEqual(contexts[1]["untrusted_player_note"], note)
        self.assertNotIn("private", json.dumps(contexts[2]))
