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

    def test_password_session_and_early_failures(self):
        from backend.main import passwords, digest
        from backend.db import Session, Token, User
        from argon2 import extract_parameters, Type

        raw = self.c.cookies["iter"]
        with Session() as s:
            t = s.get(Token, digest(raw))
            self.assertIsNone(s.get(Token, raw))
            encoded = s.get(User, t.user).password
            params = extract_parameters(encoded)
            self.assertEqual(params.type, Type.ID)
            self.assertGreaterEqual(params.memory_cost, 65536)
            self.assertGreaterEqual(params.time_cost, 3)
            self.assertNotEqual(encoded, passwords.hash(self.credentials["password"]))
            self.assertLessEqual(t.expires, int(time.time()) + 86400)
            t.expires = int(time.time()) - 10
            s.commit()
        self.assertEqual(self.c.get("/api/dota/state").status_code, 401)
        guest = TestClient(app)
        r = guest.post(
            "/api/login",
            json=dict(self.credentials, password=secrets.token_urlsafe(16)),
        )
        self.assertEqual(r.status_code, 401)
        self.assertEqual(
            guest.post(
                "/api/login", json=dict(self.credentials, name="<invalid>")
            ).status_code,
            422,
        )
        for r, code in [
            (
                guest.get(
                    "/api/dota/state", headers={"Authorization": "Bearer invalid"}
                ),
                401,
            ),
            (
                guest.post("/api/logout", headers={"Origin": "https://elsewhere.test"}),
                403,
            ),
            (
                guest.post(
                    "/api/upload?ext=dem",
                    headers={"Content-Length": str(521 * 1024**2)},
                ),
                413,
            ),
        ]:
            self.assertEqual(r.status_code, code)
            self.assertEqual(r.headers["cache-control"], "no-store")
            self.assertEqual(r.headers["x-frame-options"], "DENY")
            self.assertEqual(r.headers["referrer-policy"], "no-referrer")
            self.assertNotIn(self.credentials["password"], r.text)

    def test_cross_account_objects(self):
        from backend.db import Session, Task, User
        from backend.main import save

        with Session.begin() as s:
            u = s.query(User).filter_by(name=self.credentials["name"]).one()
            for i in range(10):
                save(s, u, "dota", demo("dota", i, int(time.time()) - 100 + i))
            task = Task(
                user=u.id,
                game="dota",
                kind="details",
                ref="1009",
                status="failed",
                data={},
            )
            s.add(task)
        note = dict(success="Test", challenge="", focus="", rating=4)
        self.c.post("/api/dota/journal/1009", json=note).raise_for_status()
        self.c.post("/api/dota/plan?key=D/10").raise_for_status()
        self.c.post("/api/dota/coach", json={"q": "D/10"}).raise_for_status()
        other = TestClient(app)
        other.post(
            "/api/signup",
            json={"name": secrets.token_hex(7), "password": secrets.token_hex(12)},
        ).raise_for_status()
        for url, data in [
            ("dota/journal/1009", note),
            ("dota/coach", dict(q="Test", mid="1009")),
            ("dota/review/1009", {}),
            ("dota/role/1009?role=mid", {}),
            ("dota/detail?mid=1009", {}),
            ("sync/" + task.id + "/retry", {}),
        ]:
            self.assertEqual(other.post("/api/" + url, json=data).status_code, 404, url)
        self.assertEqual(other.get("/api/dota/stories/1009").status_code, 404)
        other.post("/api/dota/cancel-plan")
        state = other.get("/api/dota/state").json()
        self.assertFalse(any(state[k] for k in ("notes", "rows", "plans", "chat")))
        self.assertFalse(
            self.c.get("/api/dota/state").json()["plans"][0].get("cancelled")
        )

    def test_shared_quota_across_sessions(self):
        other = TestClient(app, client=("192.0.2.1", 1001))
        other.post("/api/login", json=self.credentials).raise_for_status()
        for i in range(12):
            self.assertEqual(self.c.post(f"/api/sync/{i}/retry").status_code, 404)
        r = other.post("/api/sync")
        self.assertEqual(r.status_code, 429)
        self.assertTrue(r.headers["retry-after"].isdigit())
        self.assertEqual(other.get("/api/sync").status_code, 200)
        for _ in range(12):
            other.post("/api/login", json={})
        self.assertEqual(other.post("/api/login", json={}).status_code, 429)

    def test_five_games_and_diagnostics(self):
        self.c.post("/api/demo")
        for q in [
            "Сравни последние пять матчей",
            "Найди мои основные ошибки",
            "Оцени сильные и слабые стороны",
            "Предложи персональную тренировку",
            "Какие показатели мне улучшить и почему?",
            "Разбери мой последний матч",
        ]:
            self.c.post("/api/dota/coach", json={"q": q}).raise_for_status()
        state = self.c.get("/api/dota/state").json()
        table, issue, balance, exercise, improve, review = state["chat"]
        self.assertEqual(table["proof"]["kind"], "window")
        self.assertEqual(
            [p["mid"] for p in table["proof"]["points"]],
            [str(i) for i in range(1005, 1010)],
        )
        self.assertIn("K/D/A", table["answer"])
        self.assertIn("медиана", issue["answer"])
        self.assertIn("Зона внимания", balance["answer"])
        self.assertIn("Цель по D/10", exercise["answer"])
        self.assertIn("600", improve["answer"])
        self.assertIn("Роль", review["answer"])
        self.assertEqual(review["proof"]["kind"], "match")

    def test_sse_verification_and_limits(self):
        import httpx
        from backend import remote
        from backend.dialog import validate

        client = httpx.AsyncClient
        for advice in [
            "Ты умер почти в три раза чаще.",
            "D/10 показывает отношение смертей к убийствам.",
            "Делай 200 убийств.",
            "<img>",
            "[link](https://example.test)",
        ]:
            with self.assertRaises(ValueError):
                validate(advice)

        def response(req):
            return httpx.Response(status, text=payload)

        for status, payload, mode, phrase in [
            (
                200,
                'data: {"choices":[{"delta":{"reasoning":"hidden"}}]}\n\ndata:{"choices":[{"delta":{"content":"Проверь обзор."}}]}\n\ndata: {"choices":[]}\n\ndata: [DONE]\n',
                "ai",
                "Проверь обзор.",
            ),
            (
                200,
                'data: {"choices":[{"finish_reason":"length","delta":{"content":"hidden"}}]}\n\ndata: [DONE]\n',
                "rules",
                "проверить",
            ),
            (429, "hidden", "rules", "Лимит модели"),
            (401, "hidden", "rules", "отклонил доступ"),
        ]:
            with (
                patch.dict(os.environ, {"GROQ_API_KEY": "fixture"}),
                patch.object(
                    remote.httpx,
                    "AsyncClient",
                    lambda **opts: client(
                        **opts, transport=httpx.MockTransport(response)
                    ),
                ),
            ):
                res = self.c.post("/api/dota/coach", json={"q": "Тест"})
            self.assertIn(phrase, res.text)
            self.assertNotIn("hidden", res.text)
            saved = self.c.get("/api/dota/state").json()["chat"][-1]
            self.assertEqual((saved["mode"], saved["answer"]), (mode, res.text))

    def test_independent_metrics_and_time_boundary(self):
        from backend.engine import comparable

        sample = dict(
            match_id=1, start_time=1, player_slot=128, duration=1499, deaths=5
        )
        short = dota(sample, "Test")
        self.assertEqual(short["metrics"]["D/10"], 2.0)
        self.assertNotIn("KDA", short["metrics"])
        del sample["deaths"]
        full = dota(
            dict(sample, kills=2, assists=3, duration=1500), "Test", dict(dire_score=20)
        )
        self.assertEqual(full["metrics"]["KP%"], 25)
        self.assertNotIn("D/10", full["metrics"])
        self.assertEqual(comparable([short, full], "D/10")[0], [full])

    def test_partial_detail_preserves_history(self):
        from backend.remote import merge_detail

        original = dict(lane=2, win=False, role="support", metrics={"GPM": 410, "D": 5})
        result = merge_detail(
            original,
            dict(lane=None, win=None, metrics={"GPM": None, "D": 4, "KP%": 20}),
        )
        self.assertEqual(
            (result["role"], result["lane"], result["win"]), ("support", 2, False)
        )
        self.assertEqual(result["metrics"], {"GPM": 410, "D": 4, "KP%": 20})

    def test_context_limit_and_future_exclusion(self):
        contexts = []

        async def provider(context, q):
            contexts.append(context)
            yield "Проверь обзор перед переходом на линию."

        with patch(
            "backend.remote.history",
            return_value=("Fixture", [demo("dota", i, 100 + i) for i in range(10)]),
        ):
            self.c.post("/api/dota/import?uid=1").raise_for_status()
        with (
            patch("backend.remote.enabled", return_value=True),
            patch("backend.remote.provider", provider),
        ):
            question = dict(mid="1007", q="Сравни последние 5 игр")
            response = self.c.post("/api/dota/coach", json=question)
            self.assertIn("Проверь обзор", response.text)
            self.assertEqual(
                [x["id"] for x in contexts[0]["matches"]],
                [str(i) for i in range(1003, 1008)],
            )
            self.assertNotIn("history", contexts[0])
            self.assertNotIn("1009", json.dumps(contexts[0]))
            saved = self.c.get("/api/dota/state").json()["chat"][-1]
            self.assertEqual(response.text, saved["answer"])
            self.assertEqual(saved["mode"], "ai")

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

    def test_selected_match_does_not_consult_future(self):
        self.c.post("/api/demo")
        data = self.c.get("/api/cs2/state").json()
        row = data["rows"][-2]
        self.assertEqual(row["id"], "2008")
        self.c.post(
            "/api/cs2/coach", json={"q": "Как изменился ADR?", "mid": row["id"]}
        ).raise_for_status()
        item = self.c.get("/api/cs2/state").json()["chat"][-1]
        proof = item["proof"]
        self.assertEqual(proof["kind"], "match")
        self.assertEqual(proof["now"], row["metrics"]["ADR"])
        self.assertEqual([x["mid"] for x in proof["points"]], ["2000", "2004", "2008"])
        self.assertIsNone(proof["before"])
        self.assertIn("минимум три", item["answer"])
        self.assertEqual(
            self.c.post(
                "/api/cs2/coach", json={"q": "ADR", "mid": "not-mine"}
            ).status_code,
            404,
        )

    def test_missing_dota_samples(self):
        row = dict(
            hero_id=1,
            hero_key="hero",
            match_id=3,
            start_time=1,
            duration=1100,
            player_slot=0,
            deaths=1,
            gold_t=[0] * 10 + [None],
            lh_t=list(range(11)),
            purchase_log=[
                {},
                dict(time=None),
                dict(time=10, key="boots"),
                dict(time=3, key="branch"),
            ],
        )
        details = dict(
            players=[dict(player_slot=128, kills_log=[dict(key="hero", time=601)])]
        )
        result = dota(row, "Test", details)
        self.assertEqual(result["items"], [(3, "branch"), (10, "boots")])
        m = result["metrics"]
        self.assertNotIn("Early gold/min", m)
        self.assertEqual(m["Early LH/min"], 1)
        self.assertEqual(m["Mid deaths"], 1)
        self.assertNotIn("Late deaths", m)
        row["deaths"] = 2
        self.assertNotIn("Mid deaths", dota(row, "Test", details)["metrics"])

    def test_coach_snapshot(self):
        self.c.post("/api/demo")
        self.c.post("/api/cs2/plan", params={"key": "FD%"})
        self.c.post("/api/cs2/coach", json={"q": "Что с первыми смертями?"})
        state = self.c.get("/api/cs2/state").json()
        proof = state["chat"][-1]["proof"]
        self.assertEqual(proof["key"], "FD%")
        self.assertEqual(proof["goal"]["count"], 0)
        self.assertEqual(
            proof["now"], next(x["now"] for x in state["dna"] if x["key"] == "FD%")
        )
        self.c.post("/api/cs2/next")
        self.assertEqual(
            self.c.get("/api/cs2/state").json()["chat"][-1]["proof"], proof
        )
        self.assertEqual(self.c.get("/api/dota/state").json()["chat"], [])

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
        for _ in range(175):
            response = self.c.get(url)
            response.raise_for_status()
            res = response.json()
            if res["status"] != "processing":
                return url, res
            time.sleep(2 if ext.startswith("dem") else 0.1)
        self.fail("worker timeout")

    @patch.dict(os.environ, {"CLI_ONLY": "1"})
    def test_browser_events(self):
        # The free profile accepts projections but never invokes a native parser.
        self.assertEqual(
            self.c.post("/api/upload?ext=dem", content=b"x").status_code, 413
        )
        uid = "76561197964020430"
        data = dict(
            id="d" * 64,
            map="de_mirage",
            snapshots=[[10, uid, "Player", 2, 1234]],
            events=[
                dict(tick=t, event_name=k, is_warmup_period=False, **values)
                for t, k, values in [
                    (10, "round_freeze_end", {}),
                    (
                        11,
                        "player_hurt",
                        dict(
                            attacker_steamid=uid,
                            user_steamid="123",
                            user_team_num=3,
                            weapon="p250",
                            dmg_health=120,
                            health=0,
                        ),
                    ),
                    (13, "round_end", dict(winner="T")),
                ]
            ],
        )
        with patch("backend.parser_service.subprocess.run") as native:
            url, j = self.upload("events", json.dumps(data).encode())
            self.assertEqual(j["players"], {uid: "Player"})
            self.assertEqual(self.c.post(url + "?uid=" + uid).status_code, 200)
            row = self.c.get("/api/cs2/state").json()["rows"][0]
            self.assertEqual(row["source"], "browser")
            self.assertEqual(row["metrics"]["ADR"], 100)
            data["events"][1]["dmg_health"] = -1
            self.assertEqual(
                self.upload("events", json.dumps(data).encode())[1]["status"], "failed"
            )
            native.assert_not_called()

    def test_worker_wakes_after_commit(self):
        from backend import tasks
        from backend.db import Session, Task, User

        with Session.begin() as s:
            uid = s.query(User).filter_by(name=self.credentials["name"]).one().id
            tasks.enqueue(s, uid, "cs2", "sync", "latest", {})
            s.flush()
            tasks.wake.clear()
        self.assertTrue(tasks.wake.is_set())
        self.assertEqual(tasks.idle_timeout(), 1)
        with Session.begin() as s:
            s.query(Task).filter_by(user=uid).delete()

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
        self.assertEqual(row["metrics"]["ADR"], 120.7)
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

    def test_time_provenance(self):
        uid = "123"
        doc = dict(
            version=1,
            id="f" * 64,
            map="de_mirage",
            players={
                uid: dict(
                    name="Test", metrics={"ADR": 90}, rounds=[], weapons={}, win=True
                )
            },
        )
        url, _ = self.upload("json", json.dumps(doc).encode())
        mid = self.c.post(url + "?uid=123").json()["mid"]
        state = lambda: self.c.get("/api/cs2/state").json()
        row = state()["rows"][0]
        self.assertIsNone(row["played_at"])
        self.assertFalse(state()["dna"])
        path = "/api/cs2/date/" + mid
        self.assertEqual(self.c.post(path + "?played_at=123").status_code, 422)
        when = int(time.time()) - 86400
        self.assertEqual(self.c.post(path + f"?played_at={when}").status_code, 200)
        saved = state()["rows"][0]
        self.assertEqual(
            (saved["time"], saved["time_source"], saved["imported_at"]),
            (when, "manual", row["imported_at"]),
        )
        plan = self.c.post("/api/cs2/plan?key=ADR").json()
        self.assertGreater(plan["after"], when)
        self.c.post("/api/cs2/cancel-plan")
        self.assertTrue(state()["plans"][0]["cancelled"])
        self.assertEqual(self.c.post("/api/cs2/plan?key=ADR").status_code, 200)
        self.assertEqual(self.c.post("/api/cs2/review/missing").status_code, 404)

    def test_background_sync(self):
        from backend import tasks
        from backend.db import Session, Task

        uid = "76561197960265772"
        self.assertIn("welcome", self.callback(self.assertion(uid)))
        with Session.begin() as s:
            # Other tests share a database. Isolate claims from their queued fixtures.
            s.query(Task).update(dict(due=int(time.time()) + 600))
        self.c.post("/api/sync")
        job = tasks.claim()
        self.assertTrue(job)
        self.assertFalse(tasks.claim())
        with patch(
            "backend.remote.page", return_value=("player", [demo("dota", 2, 123)])
        ) as f:
            tasks.work(job)
            f.assert_called_once_with("44", 0)
        data = self.c.get("/api/dota/state").json()
        self.assertEqual(len(data["rows"]), 1)
        self.assertEqual(data["rows"][0]["time_source"], "opendota")
        mid = data["rows"][0]["id"]
        self.assertEqual(
            self.c.post(f"/api/dota/role/{mid}?role=support").status_code, 200
        )
        self.assertNotIn("GPM", self.c.get("/api/dota/state").json()["drills"])
        job = tasks.claim()
        self.c.post("/api/connections/dota/stop")
        with self.assertRaises(tasks.Revoked):
            tasks.work(job)
        self.c.post("/api/sync")
        self.assertEqual(self.c.get("/api/sync").json()["active"], 0)

    def test_replay_task(self):
        from backend import tasks, steam, coordinator
        from backend.db import Session, Task
        from cryptography.fernet import Fernet

        uid = "76561197960265774"
        self.callback(self.assertion(uid))
        path = "/api/connections/cs2"
        setup = dict(auth="test-private-code", code="CSGO" + "-ABCDE" * 5)
        with Session.begin() as s:
            s.query(Task).update(dict(due=int(time.time()) + 600))
        with (
            patch.dict(os.environ, STEAM_ENCRYPTION_KEY=Fernet.generate_key().decode()),
            patch.object(steam, "next_code", return_value=None),
        ):
            self.assertEqual(self.c.post(path, json=setup).status_code, 200)
            with patch.object(
                coordinator, "lookup", side_effect=coordinator.Unavailable("Нет записи")
            ):
                tasks.tick()
            info = self.c.get("/api/sync").json()["tasks"][0]
            self.assertEqual(info["status"], "unavailable")
            self.assertNotIn(setup["code"], str(info))
            self.c.post("/api/sync/" + info["id"] + "/retry")
            played = int(time.time()) - 900
            data = dict(
                id="a" * 64,
                map="de_mirage",
                players={uid: dict(name="Example", metrics={"ADR": 40})},
            )
            with (
                patch.object(
                    coordinator,
                    "lookup",
                    return_value=dict(id="42", played=played, url="test"),
                ),
                patch.object(coordinator, "download"),
                patch("backend.jobs.parse_file", return_value=data),
            ):
                tasks.tick()
            row = self.c.get("/api/cs2/state").json()["rows"][0]
            self.assertEqual((row["source"], row["played_at"]), ("gc", played))
            self.assertEqual(
                self.c.post(
                    "/api/cs2/date/" + row["id"] + f"?played_at={played}"
                ).status_code,
                409,
            )
        for url in [
            "https://localhost/",
            "https://replay1.valve.net.invalid/730/123456789.dem",
        ]:
            with self.assertRaises(coordinator.Unavailable):
                coordinator.download(url, Path("."))

    def test_controls(self):
        for g, adapter in games.items():
            rows = [demo(g, i, i) for i in range(10)]
            key = "FD%" if g == "cs2" else "D/10"
            plan = adapter.start(rows, key, 10)
            future = []
            for i in range(plan["length"]):
                metrics = {key: 0, **plan["controls"]}
                future.append(
                    dict(
                        rows[-1],
                        id=str(200 + i),
                        time=plan["after"] + 1 + i,
                        metrics=metrics,
                    )
                )
            self.assertEqual(adapter.progress(plan, future[:1])["status"], "В работе")
            self.assertEqual(
                adapter.progress(plan, future)["status"], "Закрепить результат"
            )
            for x in future:
                x["metrics"][key] = 100
            self.assertEqual(
                adapter.progress(plan, future)["status"], "Повторить тренировку"
            )
            for x in future:
                x["metrics"].pop(adapter.guard, None)
            self.assertIn("Предварительно", adapter.progress(plan, future)["status"])
            self.assertEqual(
                adapter.progress(plan, [dict(x, mode="other") for x in future])[
                    "count"
                ],
                0,
            )

    def test_coach_validation(self):
        from backend import coach
        import httpx, asyncio
        from pydantic import ValidationError

        data = dict(
            interpretation="Что проверишь в следующей игре?",
            action="Проверь обзор перед переходом.",
            caveat="Пока слишком мало наблюдений.",
        )
        for invalid in [
            dict(evidence="F9"),
            dict(evidence="F1", action="Ты погиб в раунде 18"),
        ]:
            with self.assertRaises(ValidationError):
                coach.Advice.model_validate({**data, **invalid})
        rows = [demo("cs2", i, i) for i in range(10)]
        report = coach.build("cs2", rows, rows[4]["id"], [])
        self.assertNotIn(
            rows[-1]["id"], [p["mid"] for f in report["facts"] for p in f["points"]]
        )
        for status in (401, 403, 429):
            with (
                patch("httpx.AsyncClient.post", return_value=httpx.Response(status)),
                self.assertRaises(coach.ProviderError),
            ):
                asyncio.run(coach.generate(report, "cs2"))

    def test_auto_key_format(self):
        from backend.steam import cipher

        with patch.dict(os.environ, STEAM_ENCRYPTION_KEY=secrets.token_hex(32)):
            self.assertEqual(cipher().decrypt(cipher().encrypt(b"test")), b"test")

    def test_incomplete_stream_and_undated_match(self):
        self.assertEqual(self.c.post("/api/cs2/review/missing").status_code, 404)
        doc = dict(
            version=1,
            id="f" * 64,
            map="de_mirage",
            players={
                "123": dict(
                    name="test", metrics={"ADR": 90}, rounds=[], weapons={}, win=None
                )
            },
        )
        path, _ = self.upload("json", json.dumps(doc).encode())
        self.c.post(path + "?uid=123").raise_for_status()

        async def broken(*args):
            yield "unsupported 999"
            raise ValueError()

        with (
            patch("backend.remote.enabled", return_value=True),
            patch("backend.remote.provider", broken),
        ):
            r = self.c.post("/api/cs2/coach", json={"q": "Что улучшить?"})
        self.assertNotIn("999", r.text)
        self.assertIn("90", r.text)
        self.assertEqual(
            r.text, self.c.get("/api/cs2/state").json()["chat"][-1]["answer"]
        )

    def test_home_recovery(self):
        from backend import tasks, jobs
        from backend.db import Session, Task, Job, Steam

        steamid = "76561197960265799"
        self.callback(self.assertion(steamid))
        tasks.schedule()
        with Session.begin() as s:
            uid = s.get(Steam, steamid).user
            t = s.query(Task).filter_by(user=uid, kind="sync", game="dota").one()
            t.status, t.lease, t.due = "sync", "expired", tasks.now() + 400
            j = Job(user=uid, game="cs2", digest="digest", status="processing", data={})
            s.add(j)
            blocked = Task(
                user=uid,
                game="cs2",
                kind="replay",
                ref="pending-gc",
                status="unavailable",
                data={"code": "encrypted", "waiting_for_gc": True},
            )
            s.add(blocked)
        with patch("backend.coordinator.configured", return_value=True):
            tasks.recover_leases()
        with Session.begin() as s:
            resumed = s.get(Task, blocked.id)
            self.assertEqual(
                (resumed.status, resumed.data), ("queued", {"code": "encrypted"})
            )
            s.delete(resumed)
        with Session() as s:
            row = s.get(Task, t.id)
            self.assertEqual((row.status, row.lease), ("queued", None))
            self.assertLessEqual(row.due, tasks.now())
            with self.assertRaises(tasks.Revoked):
                tasks.owned(s, (t.id, "expired"))
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, UPLOAD_SPOOL=tmp),
        ):
            folder = Path(tmp) / j.id
            folder.mkdir()
            (folder / "upload.json").write_text(
                json.dumps(
                    dict(
                        version=1,
                        id="f" * 64,
                        map="de_mirage",
                        players={
                            "123": dict(
                                name="test",
                                metrics={"ADR": 90},
                                rounds=[],
                                weapons={},
                                win=None,
                            )
                        },
                    )
                )
            )
            jobs.recover()
            jobs.pool.submit(lambda: None).result(timeout=10)
            self.assertFalse(folder.exists())
            with Session() as s:
                self.assertEqual(s.get(Job, j.id).status, "ready")

    def test_home_tunnel(self):
        from backend import steam, main
        from urllib.parse import parse_qs, urlsplit

        site = "https://iter.example.ts.net"
        with (
            patch.dict(os.environ, PUBLIC_URL=site),
            patch.object(steam, "PROD", True),
            patch.object(main, "origin", site),
        ):
            target = "/api/steam/start?purpose=login"
            for headers in ({}, {"Origin": "https://example.invalid"}):
                self.assertEqual(
                    self.c.post(target, json={}, headers=headers).status_code, 403
                )
            r = self.c.post(target, json={}, headers={"Origin": site})
            fields = parse_qs(urlsplit(r.json()["url"]).query)
            self.assertEqual(fields["openid.realm"], [site + "/"])
            self.assertTrue(
                fields["openid.return_to"][0].startswith(
                    site + "/api/steam/callback?state="
                )
            )
            self.assertIn("Secure", r.headers["set-cookie"])
            r = self.c.get("/ready", headers={"Origin": "https://example.invalid"})
            self.assertEqual(r.headers["access-control-allow-origin"], "*")
            self.assertNotIn("access-control-allow-credentials", r.headers)
            self.assertNotIn(
                "access-control-allow-origin",
                self.c.get(
                    "/api/cs2/state", headers={"Origin": "https://example.invalid"}
                ).headers,
            )

    def test_home_local_model(self):
        from backend import remote
        import httpx

        url = "http://ollama:11434/v1"
        with (
            patch.dict(
                os.environ,
                LLM_PROVIDER="ollama",
                OLLAMA_BASE_URL=url,
                OLLAMA_MODEL="local",
                GROQ_API_KEY="cloud",
            ),
            patch.object(
                remote.httpx,
                "get",
                return_value=httpx.Response(200, json={"data": [{"id": "local"}]}),
            ) as get,
        ):
            result = remote.diagnostics()
            self.assertEqual(result["provider"], "Ollama")
            self.assertEqual(result["status"], "Модель есть в каталоге")
            get.assert_called_once_with(
                url + "/models", headers={"Authorization": "Bearer ollama"}, timeout=6
            )
            self.assertIn("max_tokens", remote.token_limit())
