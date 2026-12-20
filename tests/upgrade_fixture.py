"""Only for the throwaway stack in upgrade.yml. Run on both sides of the upgrade."""

import sys
import time
from backend.db import (
    Session,
    User,
    Steam,
    Account,
    Plan,
    Chat,
    Journal,
    Task,
    Job,
    Token,
    Match,
)
from backend.main import demo, games, digest, passwords, save, matches, state
from backend.steam import cipher
from backend.timeline import clock_fields

with Session.begin() as s:
    user = s.query(User).filter_by(name="migration-test").first()
    if sys.argv[1] == "before":
        assert not s.query(User).count()
        user = User(
            name="migration-test", password=passwords.hash("only-in-disposable-ci")
        )
        s.add(user)
        s.flush()
        uid = user.id
        # Both games paused to avoid external calls in CI.
        steamid = "76561197960265779"
        s.add(
            Steam(
                id=steamid,
                user=uid,
                profile={"name": "Test"},
                codes=cipher().encrypt(b"test-code").decode(),
            )
        )
        s.add(
            Token(
                id=digest("fixture-session"), user=uid, expires=int(time.time()) + 3600
            )
        )
        for game in games:
            kw = dict(user=uid, game=game)
            s.add(
                Account(
                    **kw,
                    data=dict(
                        uid=steamid if game == "cs2" else "51",
                        name="Test",
                        paused=True,
                        preferences=dict(goal="test", role="", favorite=""),
                    ),
                )
            )
            for i in range(10):
                row = demo(game, i, int(time.time()) - (10 - i) * 86400)
                row.update(
                    clock_fields("gc" if game == "cs2" else "opendota", row["time"])
                )
                save(s, user, game, row)
            data = matches(s, user, game)
            s.add(
                Plan(
                    **kw,
                    data=games[game].start(
                        data, "ADR" if game == "cs2" else "D/10", int(time.time())
                    ),
                )
            )
            s.add(Chat(**kw, data={"q": "test", "answer": "legacy reply"}))
            m = s.query(Match).filter_by(**kw).first()
            s.add(
                Journal(
                    match=m.id,
                    data=dict(focus="saved", success="", challenge="", rating=4),
                )
            )
        s.add(
            Job(user=uid, game="cs2", digest="old", status="ready", data={"version": 1})
        )
        s.add(
            Task(
                user=uid,
                game="cs2",
                kind="replay",
                ref="sample",
                status="retry",
                due=int(time.time()) + 86400,
                data=dict(marker="pending"),
            )
        )
    else:
        assert passwords.verify(user.password, "only-in-disposable-ci")
        assert cipher().decrypt(s.query(Steam).one().codes.encode()) == b"test-code"
        assert (
            s.query(Job).one().status == "ready"
            and s.query(Task).one().data["marker"] == "pending"
        )
        assert s.get(Token, digest("fixture-session")).user == user.id
        for g in games:
            report = state(g, user, s)
            assert report["account"]["preferences"]["goal"] == "test"
            assert (
                len(report["rows"]) == 10
                and report["dna"]
                and report["plans"][0]["count"] == 0
            )
            assert report["chat"][0]["answer"] == "legacy reply"
            assert list(report["notes"].values())[0]["focus"] == "saved"
        print(
            "Verified 1.0 account, Steam, keys, session, both profiles, analytics, plans, notes, chats and queues"
        )
