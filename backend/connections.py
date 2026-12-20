import os, time, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from .db import (
    Session,
    Task,
    Steam,
    User,
    Token,
    Challenge,
    Account,
    Match,
    Chat,
    Job,
    Plan,
    Journal,
)
from . import steam, remote, tasks as queue, coordinator
from .jobs import Replay

router = APIRouter()


@router.get("/api/version")
def app_version():
    return {"version": "1.2.0"}


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/ready")
def ready():
    try:
        with Session() as s:
            if (
                s.execute(text("select version_num from alembic_version")).scalar()
                != "003"
            ):
                raise ValueError()
            s.query(Steam.id).limit(1).all()
            s.query(Task.id).limit(1).all()
    except Exception:
        raise HTTPException(503, "Database not ready")
    return {"status": "ready"}


class Setup(BaseModel):
    auth: str = Field(pattern=r"^[A-Za-z0-9-]{8,64}$")
    code: str = Field(pattern="^" + steam.CODE + "$")


class Confirm(BaseModel):
    password: str = Field(min_length=10, max_length=128)


class Page(BaseModel):
    offset: int = Field(default=0, ge=0, le=480, multiple_of=20)
    initial: bool = False


def install(app):
    from .main import (
        session,
        user,
        issue,
        digest,
        token,
        query,
        bind,
        save,
        update,
        passwords,
        Credentials,
        cached_report,
    )

    def real(u=Depends(user)):
        if u.demo:
            raise HTTPException(403, "Нужен личный аккаунт")
        return u

    def attached(s, u):
        link = s.query(Steam).filter_by(user=u.id).first()
        if not link:
            raise HTTPException(409, "Сначала подключи Steam")
        return link

    @router.post("/api/steam/start")
    def start(
        req: Request,
        res: Response,
        purpose: Literal["login", "link"] = "login",
        s=Depends(session),
    ):
        if purpose == "link":
            real(user(req, s))
        return steam.begin(s, res, purpose, digest(token(req)))

    @router.get("/api/steam/callback")
    def finish(req: Request, s=Depends(session)):
        sid = digest(token(req))
        try:
            purpose, uid = steam.verify(req, s, sid)
            link = s.get(Steam, uid)
            if purpose == "link":
                u = real(user(req, s))
                if (link and link.user != u.id) or s.query(Steam).filter(
                    Steam.user == u.id, Steam.id != uid
                ).first():
                    raise HTTPException(409)
                for a in s.query(Account).filter_by(user=u.id):
                    if a.data["uid"] != (
                        uid if a.game == "cs2" else steam.account(uid)
                    ):
                        raise HTTPException(409)
            elif link:
                u = s.get(User, link.user)
            else:
                u = User(name="steam:" + secrets.token_hex(12))
                s.add(u)
                s.flush()
            if not link:
                link = Steam(id=uid, user=u.id, history=[])
                s.add(link)
            link.profile = steam.profile(uid)
            s.query(Token).filter_by(id=sid).delete()
            res = RedirectResponse("/#/app/cs2/connections/welcome", 303)
            issue(u, s, res)
        except (HTTPException, IntegrityError) as err:
            s.rollback()
            code = 409 if isinstance(err, IntegrityError) else err.status_code
            res = RedirectResponse("/#/login/steam/" + str(code), 303)
        res.delete_cookie(steam.COOKIE, secure=steam.PROD, httponly=True)
        res.headers["Referrer-Policy"] = "no-referrer"
        return res

    @router.get("/api/connections")
    def connections(req: Request, u=Depends(real), s=Depends(session)):
        link = s.query(Steam).filter_by(user=u.id).first()
        games = {}
        for g in ("cs2", "dota"):
            a = query(s, Account, u, g).first()
            games[g] = dict(
                count=query(s, Match, u, g).count(), account=a.data if a else None
            )
        return dict(
            games=games,
            code_search=bool(
                os.getenv("STEAM_API_KEY") and os.getenv("STEAM_ENCRYPTION_KEY")
            ),
            local=bool(u.password),
            auto=coordinator.configured(),
            steam=dict(
                uid=link.id,
                dota=steam.account(link.id),
                **link.profile,
                configured=bool(link.codes),
                checked=link.checked,
                found=len(link.history or []),
            )
            if link
            else None,
            sessions=[
                dict(
                    current=t.id == digest(token(req)),
                    expires=t.expires,
                    ref=digest(t.id),
                )
                for t in s.query(Token).filter(
                    Token.user == u.id, Token.expires > time.time()
                )
            ],
        )

    @router.post("/api/sessions/revoke")
    def revoke(ref: str, req: Request, u=Depends(real), s=Depends(session)):
        for t in s.query(Token).filter_by(user=u.id):
            if digest(t.id) == ref and t.id != digest(token(req)):
                s.delete(t)
                s.commit()
                return {}
        raise HTTPException(404, "Сессия не найдена")

    @router.post("/api/local")
    def local(body: Credentials, req: Request, u=Depends(real), s=Depends(session)):
        if (
            u.password
            or s.get(Token, digest(token(req))).expires < time.time() + 86400 - 600
        ):
            raise HTTPException(403, "Нужен недавний вход через Steam")
        u.name = body.name.lower()
        u.password = passwords.hash(body.password)
        s.query(Token).filter(
            Token.user == u.id, Token.id != digest(token(req))
        ).delete()
        s.commit()
        return {}

    @router.post("/api/account/{action}")
    def remove(
        action: Literal["delete", "unlink"],
        req: Request,
        res: Response,
        body: Confirm,
        u=Depends(real),
        s=Depends(session),
    ):
        if not u.password:
            raise HTTPException(409, "Сначала настрой локальный вход")
        from argon2.exceptions import VerificationError

        try:
            passwords.verify(u.password, body.password)
        except VerificationError:
            raise HTTPException(403, "Проверь пароль")
        s.query(Task).filter_by(user=u.id).delete()
        s.query(Steam).filter_by(user=u.id).delete()
        s.query(Challenge).filter(
            Challenge.session.in_(s.query(Token.id).filter_by(user=u.id))
        ).delete(synchronize_session=False)
        s.query(Token).filter_by(user=u.id).delete()
        if action == "unlink":
            return issue(u, s, res)
        s.query(Journal).filter(
            Journal.match.in_(s.query(Match.id).filter_by(user=u.id))
        ).delete(synchronize_session=False)
        for cls in (Task, Account, Match, Job, Plan, Chat):
            s.query(cls).filter_by(user=u.id).delete()
        s.delete(u)
        s.commit()
        cached_report.cache_clear()
        res.delete_cookie("iter")
        return {}

    @router.post("/api/connections/{game}/stop")
    def stop(game: Literal["dota", "cs2"], u=Depends(real), s=Depends(session)):
        a = query(s, Account, u, game).first()
        query(s, Task, u, game).delete()
        if not a and game == "dota":
            link = attached(s, u)
            a = Account(
                game=game,
                user=u.id,
                data=dict(uid=steam.account(link.id), name=link.profile["name"]),
            )
            s.add(a)
        if a:
            a.data = dict(a.data, paused=True)
        if game == "cs2":
            link = attached(s, u)
            link.codes = None
            link.checked = None
            link.history = []
        s.commit()
        return {}

    @router.post("/api/connections/cs2")
    def scan(body: Setup | None = None, u=Depends(real), s=Depends(session)):
        link = attached(s, u)
        if link.checked and not body and time.time() - link.checked < 30:
            raise HTTPException(429, "Подожди 30 секунд перед обновлением")
        bind(s, u, "cs2", link.id, link.profile["name"])
        return steam.scan(s, link, (body.auth, body.code) if body else None)

    @router.post("/api/connections/dota")
    def sync(body: Page, u=Depends(real), s=Depends(session)):
        link = attached(s, u)
        uid = steam.account(link.id)
        name, rows = remote.page(uid, body.offset)
        ids = {r["id"] for r in rows}
        old = query(s, Match, u, "dota").filter(Match.key.in_(ids)).count()
        bind(s, u, "dota", uid, name)
        for row in rows:
            save(s, u, "dota", row)
        for row in rows[:3]:
            queue.detail_task(s, u.id, row)
        return dict(
            **update(s, u, "dota"),
            added=len(ids) - old,
            more=len(rows) == 20 and (body.initial or not old) and body.offset < 480,
        )

    @router.post("/api/sync")
    def begin_sync(u=Depends(real), s=Depends(session)):
        queue.refresh(s, u)
        return {}

    @router.get("/api/sync")
    def sync_status(u=Depends(real), s=Depends(session)):
        owned = s.query(Task).filter_by(user=u.id)
        active = owned.filter(Task.status.in_(queue.ACTIVE)).count()
        rows = (
            owned.order_by(Task.status.in_(queue.ACTIVE).desc(), Task.due.desc())
            .limit(30)
            .all()
        )

        def info(t):
            return dict(
                id=t.id,
                kind=t.kind,
                game=t.game,
                status=t.status,
                mid=t.data.get("mid"),
                added=t.data.get("added"),
                error=t.data.get("error")
                if t.status in ("failed", "unavailable", "retry")
                else None,
            )

        return dict(
            active=active,
            auto=coordinator.configured(),
            tasks=[info(t) for t in rows[:30]],
        )

    @router.post("/api/sync/{tid}/retry")
    def retry(tid: str, u=Depends(real), s=Depends(session)):
        t = s.query(Task).filter_by(id=tid, user=u.id).with_for_update().first()
        if not t or t.status not in ("failed", "unavailable"):
            raise HTTPException(404)
        t.attempts = 0
        t.due = queue.now()
        t.status = "queued"
        s.commit()
        queue.wake.set()
        return {}

    @router.post("/api/connect/token")
    def connect_token(req: Request, u=Depends(real), s=Depends(session)):
        link = attached(s, u)
        raw = secrets.token_urlsafe(32)
        sid = digest(token(req))
        s.query(Challenge).filter_by(session=sid, purpose="upload").delete()
        s.add(
            Challenge(
                id=digest(raw),
                binding=link.id,
                session=sid,
                expires=int(time.time()) + 600,
                purpose="upload",
            )
        )
        s.commit()
        return dict(ticket=raw)

    @router.post("/api/connect/import")
    def receive(req: Request, body: Replay, s=Depends(session)):
        raw = req.headers.get("authorization", "")
        if not raw.startswith("Connect ") or req.cookies:
            raise HTTPException(403)
        ticket = s.get(Challenge, digest(raw[8:]))
        if not ticket or ticket.purpose != "upload" or ticket.expires <= time.time():
            raise HTTPException(403)
        active = s.get(Token, ticket.session)
        if not active or active.expires <= time.time():
            raise HTTPException(403)
        u = s.get(User, active.user)
        uid = attached(s, u).id
        if (
            uid != ticket.binding
            or uid not in body.players
            or "ADR" not in body.players[uid].metrics
        ):
            raise HTTPException(400, "Нет данных твоего игрока")
        if s.query(Challenge).filter_by(id=ticket.id).delete() != 1:
            raise HTTPException(403)
        if query(s, Match, u, "cs2").filter_by(key=body.id).first():
            raise HTTPException(409, "Уже добавлено")
        participant = body.players[uid]
        bind(s, u, "cs2", uid, participant.name)
        save(
            s,
            u,
            "cs2",
            dict(
                **participant.model_dump(),
                id=body.id,
                time=int(time.time()),
                title=body.map,
                mode="CS2",
            ),
        )
        update(s, u, "cs2")
        return {"imported": True}

    @router.get("/api/model")
    def model(u=Depends(real)):
        return remote.diagnostics()

    app.include_router(router)
