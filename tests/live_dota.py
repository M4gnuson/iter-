"""Opt-in OpenDota smoke. Local Steam link fixture, no real login or service keys."""

import os
import tempfile

from alembic import command
from alembic.config import Config

with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(
        DATABASE_URL=f"sqlite:///{tmp}/smoke.db",
        ITER_HOME="0",
        LLM_PROVIDER="groq",
        GROQ_API_KEY="",
        LLM_API_KEY="",
    )
    command.upgrade(Config("alembic.ini"), "head")
    from backend import tasks, steam, main
    from backend.db import User, Session, Steam, Task, Account

    with Session.begin() as s:
        user = User(name="temporary")
        s.add(user)
        s.flush()
        s.add(Steam(user=user.id, id=str(steam.BASE + 86745912)))
    for i in range(2):
        tasks.schedule()
        for _ in range(5):
            if not tasks.tick():
                break
        with Session.begin() as s:
            job = s.query(Task).filter_by(kind="sync").one()
            rows = main.matches(s, user, "dota")
            print(
                "Sync",
                i + 1,
                job.status,
                "added",
                job.data.get("added"),
                "total",
                len(rows),
            )
            assert job.status == "ready" and rows
            if i:
                assert job.data["added"] == 0
            report = main.prepare(s, user, "dota", rows[-1]["id"])
            details = sum(bool(r.get("detailed")) for r in rows)
            print("Detailed", details, "report facts", len(report["facts"]))
            assert details and report["facts"]
            # Advance the scheduler past the two-minute cooldown.
            account = s.query(Account).one()
            account.data = dict(account.data, synced=1)
            job.due = 1
