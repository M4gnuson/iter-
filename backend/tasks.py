"""One bounded worker per deployment. Durable jobs with expiring claims."""

from contextlib import asynccontextmanager
import os, secrets, time, tempfile, threading
from pathlib import Path
from fastapi import HTTPException
from sqlalchemy import event, func
from sqlalchemy.exc import IntegrityError
from .db import Session, Task, Steam, User, Match, Account
from . import coordinator, steam, remote, jobs
from .timeline import clock_fields

ACTIVE = ("queued", "retry", "lookup", "download", "parse", "sync", "details", "review")
FINAL = ("ready", "failed", "unavailable")
wake = threading.Event()
stop = threading.Event()


def now():
    return int(time.time())


def enqueue(s, user, game, kind, ref, data):
    if not s.query(Task).filter_by(user=user, game=game, kind=kind, ref=ref).first():
        s.add(
            Task(user=user, game=game, kind=kind, ref=ref, data=data, status="queued")
        )
        wake.set()


def refresh(s, u):
    link = s.query(Steam).filter_by(user=u.id).first()
    if not link:
        return
    for g in ("cs2", "dota"):
        a = s.query(Account).filter_by(user=u.id, game=g).first()
        if (a and a.data.get("paused")) or (g == "cs2" and not link.codes):
            continue
        synced = link.checked if g == "cs2" else a and a.data.get("synced")
        if synced and now() - synced < 120:
            continue
        prev = s.query(Task).filter_by(user=u.id, game=g, kind="sync").first()
        if prev:
            if prev.status in FINAL and prev.due <= now() - 120:
                prev.status = "queued"
                prev.attempts = 0
                prev.data = {}
                prev.due = now()
        else:
            enqueue(s, u.id, g, "sync", "latest", {})
    s.commit()
    wake.set()


def claim():
    with Session.begin() as s:
        ready = (Task.status.in_(ACTIVE), Task.due <= now())
        row = s.query(Task).filter(*ready).order_by(Task.due, Task.id).first()
        if not row:
            return None
        lease = secrets.token_hex(16)
        if (
            s.query(Task)
            .filter(Task.id == row.id, *ready)
            .update(
                dict(
                    lease=lease,
                    due=now() + 420,
                    attempts=row.attempts + 1,
                    status="lookup" if row.kind == "replay" else row.kind,
                ),
                synchronize_session=False,
            )
        ):
            return row.id, lease


class Revoked(Exception):
    pass


def owned(s, job):
    row = s.query(Task).filter_by(id=job[0], lease=job[1]).with_for_update().first()
    if not row:
        raise Revoked()
    return row


def mark(job, status, **data):
    with Session.begin() as s:
        t = owned(s, job)
        t.status = status
        t.data = {**t.data, **data}
        if status in FINAL or status in ("retry", "queued"):
            t.lease = None
            if status == "unavailable" and not data.get("waiting_for_gc"):
                t.data = {k: v for k, v in t.data.items() if k != "waiting_for_gc"}
            t.due = now() + (
                30 * 2 ** min(3, t.attempts - 1) if status == "retry" else 0
            )


def replay(job, uid, secret):
    meta = coordinator.lookup(steam.cipher().decrypt(secret.encode()).decode(), uid)
    mark(job, "download")
    with tempfile.TemporaryDirectory(prefix="iter-") as root:
        path = coordinator.download(meta["url"], Path(root))
        mark(job, "parse")
        data = jobs.pool.submit(jobs.parse_file, path).result()
    if uid not in data["players"]:
        raise coordinator.Unavailable("Игрок не найден в записи")
    from .main import bind, query, save, update

    with Session() as s:
        t = owned(s, job)
        u = s.get(User, t.user)
        if (
            not s.query(Steam)
            .filter_by(user=t.user, id=uid)
            .filter(Steam.codes.is_not(None))
            .first()
        ):
            raise Revoked()
        p = data["players"][uid]
        bind(s, u, "cs2", uid, p["name"])
        row = dict(
            **p,
            id=data["id"],
            title=data["map"],
            mode="CS2",
            steam_match=meta["id"],
            **clock_fields("gc", meta["played"]),
        )
        old = query(s, Match, u, "cs2").filter_by(key=data["id"]).first()
        if old:
            old.data = dict(row, imported_at=old.data.get("imported_at", old.created))
        else:
            save(s, u, "cs2", row)
        t.status = "ready"
        t.data = {"mid": data["id"]}
        t.lease = None
        t.due = now()
        update(s, u, "cs2")


def work(job):
    from .main import update, query, bind, save

    with Session() as s:
        t = owned(s, job)
        if t.kind == "review":
            s.commit()
            evaluate(job)
            return
        link = s.query(Steam).filter_by(user=t.user).one()
        uid = link.id
        user, kind, game, data = t.user, t.kind, t.game, t.data
        s.commit()
        if kind == "sync" and game == "cs2":
            result = steam.scan(s, link, None)
            if result["added"] == 5:
                # The API scan has a bounded page size. Resume from its persisted cursor.
                with Session.begin() as db:
                    task = owned(db, job)
                    task.status, task.lease, task.due, task.attempts = (
                        "queued",
                        None,
                        now() + 30,
                        0,
                    )
                    task.data = result
            else:
                mark(job, "ready", **result)
            return
    if kind == "replay":
        replay(job, uid, data["code"])
        return
    account = steam.account(uid)
    if kind == "details":
        detail = remote.detailed(account, data)
        with Session() as s:
            t = owned(s, job)
            u = s.get(User, user)
            m = (
                query(s, Match, u, "dota")
                .filter_by(key=data["id"])
                .with_for_update()
                .one()
            )
            if detail.get("advanced") or not m.data.get("advanced"):
                m.data = dict(m.data, **detail, detailed=True, analyzed_at=now())
            t.status = "ready"
            t.data = dict(mid=data["id"])
            t.lease = None
            t.due = now()
            update(s, u, "dota")
        return
    offset = data.get("offset", 0)
    name, rows = remote.page(account, offset)
    with Session() as s:
        t = owned(s, job)
        u = s.get(User, user)
        if not s.query(Steam).filter_by(user=user, id=uid).first():
            raise Revoked()
        old = set(
            x.key
            for x in query(s, Match, u, "dota").filter(
                Match.key.in_([r["id"] for r in rows])
            )
        )
        first_import = not query(s, Match, u, "dota").first()
        bind(s, u, "dota", account, name)
        for r in rows:
            save(s, u, "dota", r)
        # OpenDota may publish an unparsed result first. Revisit recent
        # basic reports on a later refresh, with a six-hour cooldown.
        for r in rows[:3]:
            detail_task(s, user, r)
        more = not first_import and not old and len(rows) == 20 and offset < 480
        t.data = dict(
            added=data.get("added", 0) + len(rows) - len(old), offset=offset + 20
        )
        t.status = "queued" if more else "ready"
        t.lease = None
        t.due = now()
        t.attempts = 0
        update(s, u, "dota")


def detail_task(s, user, r):
    payload = dict(id=r["id"], title=r["title"])
    existing = (
        s.query(Task)
        .filter_by(user=user, game="dota", kind="details", ref=r["id"])
        .first()
    )
    if not existing:
        enqueue(s, user, "dota", "details", r["id"], payload)
    elif (
        existing.status == "ready"
        and existing.due < now() - 21600
        and r.get("time", 0) > now() - 7 * 86400
    ):
        saved = s.query(Match).filter_by(user=user, game="dota", key=r["id"]).first()
        if saved and not saved.data.get("advanced"):
            existing.status = "queued"
            existing.attempts = 0
            existing.due = now()
            existing.data = payload
            wake.set()


def tick():
    job = claim()
    if not job:
        return False
    try:
        try:
            work(job)
        except coordinator.Pending:
            with Session() as s:
                attempt = owned(s, job).attempts
            mark(
                job,
                "retry" if attempt < 4 else "unavailable",
                error="Steam пока не выдал запись. Повтори проверку позже.",
            )
        except coordinator.NotProvisioned as exc:
            mark(job, "unavailable", error=str(exc), waiting_for_gc=True)
        except coordinator.Unavailable as exc:
            mark(job, "unavailable", error=str(exc))
        except Revoked:
            pass
        except Exception as exc:
            with Session() as s:
                t = owned(s, job)
                final = (
                    t.attempts >= 3
                    or isinstance(exc, HTTPException)
                    and exc.status_code in (400, 403, 404, 409)
                )
                reason = (
                    exc.detail
                    if isinstance(exc, HTTPException)
                    else "Не удалось получить или обработать данные"
                )
            mark(job, "failed" if final else "retry", error=reason)
    except Revoked:
        pass
    return True


@event.listens_for(Session, "before_flush")
def track_pending(session, *_):
    if any(isinstance(row, Task) for row in (*session.new, *session.dirty)):
        session.info["notify_worker"] = True


@event.listens_for(Session, "after_commit")
def notify_worker(session):
    # A worker awakened before COMMIT can miss an uncommitted enqueue.
    if session.info.pop("notify_worker", False):
        wake.set()


def idle_timeout():
    # Single dispatcher. Wake on commit or when a retry/lease becomes due.
    with Session() as s:
        due = s.query(func.min(Task.due)).filter(Task.status.in_(ACTIVE)).scalar()
    return max(1, min(1800, due - now())) if due is not None else 1800


def schedule():
    # Bound transactions and tolerate a simultaneous sync from an open dashboard.
    with Session() as s:
        users = [uid for (uid,) in s.query(Steam.user)]
    for uid in users:
        if stop.is_set():
            break
        with Session() as s:
            user = s.get(User, uid)
            if user:
                try:
                    refresh(s, user)
                except IntegrityError:
                    s.rollback()


def run():
    period = int(os.getenv("SYNC_INTERVAL_SECONDS", "0"))
    deadline = 0
    while not stop.is_set():
        wake.clear()
        try:
            if period and time.monotonic() >= deadline:
                deadline = time.monotonic() + max(120, period)
                schedule()
            if tick():
                stop.wait(1)
                continue
            timeout = idle_timeout()
            if period:
                timeout = min(timeout, max(1, deadline - time.monotonic()))
            wake.wait(timeout)
        except Exception:
            # Retry a lost connection without a tight loop.
            stop.wait(15)


def recover_leases():
    # Single instance, one worker. Retire claims belonging to the old process.
    with Session.begin() as s:
        s.query(Task).filter(Task.lease.is_not(None), Task.status.in_(ACTIVE)).update(
            dict(lease=None, status="queued", due=now()), synchronize_session=False
        )

        if coordinator.configured():
            # Stagger only recent discoveries that never reached Steam.
            skipped = (
                s.query(Task)
                .filter_by(kind="replay", game="cs2", status="unavailable")
                .filter(Task.due >= now() - 86400)
                .order_by(Task.due.desc())
            )
            delay = 0
            for row in skipped:
                if not row.data.get("waiting_for_gc"):
                    continue
                row.status, row.attempts, row.due = "queued", 0, now() + delay
                row.data = {"code": row.data["code"]}
                delay += 30


@asynccontextmanager
async def lifespan(app):
    stop.clear()
    if os.getenv("ITER_HOME") == "1":
        recover_leases()
        jobs.recover()
    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        wake.set()
        worker.join(timeout=3)


def review_task(s, user, g, report, retry=False):
    from .coach import signature

    ref = signature(report)
    job = s.query(Task).filter_by(user=user, game=g, kind="review", ref=ref).first()
    if not job:
        job = Task(
            user=user,
            game=g,
            kind="review",
            ref=ref,
            data={"mid": report["mid"]},
            status="queued",
        )
        s.add(job)
    elif retry and job.status == "failed" and job.due < now() - 15:
        job.status = "queued"
        job.attempts = 0
        job.due = now()
        job.data = {"mid": report["mid"]}
    wake.set()
    return job


def evaluate(job):
    from . import coach
    from .main import prepare
    import asyncio

    with Session() as s:
        task = owned(s, job)
        g = task.game
        report = prepare(s, s.get(User, task.user), g, task.data["mid"])
        if coach.signature(report) != task.ref or not remote.enabled():
            s.delete(task)
            s.commit()
            return
    try:
        result = asyncio.run(coach.generate(report, g))
    except coach.ProviderError as e:
        mark(job, "failed", error=str(e))
        return
    mark(job, "ready", review=result)
