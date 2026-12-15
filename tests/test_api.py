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
