from functools import lru_cache
import asyncio, json, re
import os, time, secrets, hashlib, shutil
from typing import Literal
from fastapi import FastAPI, Request, Depends, Response, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from sqlalchemy.exc import IntegrityError
from .db import User, Token, Account, Match, Chat, Job, Plan, Session, Journal
from .engine import games, demo, VERSION
from . import jobs, remote, steam, connections
from .db import Steam, Task
from .timeline import clock_fields, dated, reset_clock
from .stories import stories
from fastapi.exceptions import RequestValidationError

import logging

for logger in ("httpx", "httpcore"):
    logging.getLogger(logger).setLevel(logging.WARNING)
from . import tasks as queue, coach as mentor

app = FastAPI(
    lifespan=queue.lifespan, openapi_url=None if steam.PROD else "/openapi.json"
)
origin = (
    os.getenv("PUBLIC_URL")
    or os.getenv("RENDER_EXTERNAL_URL")
    or os.getenv("FRONTEND_URL", "http://localhost:3000")
).rstrip("/")


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    return JSONResponse({"detail": "Проверь формат полей"}, 422)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


limits = {}


@app.middleware("http")
async def guard(req: Request, call):
    path = req.url.path
    if not path.startswith("/api/"):
        res = await call(req)
        if path == "/ready":
            if "access-control-allow-credentials" in res.headers:
                del res.headers["access-control-allow-credentials"]
            res.headers["Access-Control-Allow-Origin"] = "*"
            res.headers["Cache-Control"] = "no-store"
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' https://avatars.steamstatic.com https://avatars.akamai.steamstatic.com; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
            if path in ("/", "/index.html")
            else "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'"
            if path == "/parser/worker.js"
            else "default-src 'self'"
        )
        return res
    if (
        steam.PROD
        and path != "/api/connect/import"
        and req.method == "POST"
        and req.headers.get("origin") != origin
    ):
        return JSONResponse({}, 403)
    cap = (
        520 * 1024**2
        if path == "/api/upload"
        else 4 * 1024**2
        if path == "/api/connect/import"
        else 16384
    )
    if (
        req.method == "POST"
        and "transfer-encoding" in req.headers
        and path != "/api/upload"
    ):
        return JSONResponse({}, 411)
    size = req.headers.get("content-length", "0")
    if len(size) > 12 or not size.isdecimal() or int(size) > cap:
        return JSONResponse({"detail": "Превышен размер файла"}, 413)
    if (
        req.method == "POST"
        and path != "/api/upload"
        and "content-length" not in req.headers
    ):
        return JSONResponse({}, 411)
    if (
        req.method == "POST"
        and req.headers.get("origin")
        and req.headers["origin"] != origin
        and (
            steam.PROD
            or req.headers.get("origin").split("://")[-1] != req.headers.get("host")
        )
    ):
        return JSONResponse({}, 403)
    if (
        req.method == "POST"
        and req.headers.get("sec-fetch-site") == "cross-site"
        and req.headers.get("origin") != origin
    ):
        return JSONResponse({}, 403)
    minute = int(time.time() / 60)
    # Do not let arbitrary path segments create counters or bypass a bucket.
    bucket = "*"
    if path in {
        "/api/login",
        "/api/signup",
        "/api/steam/start",
        "/api/steam/callback",
        "/api/demo",
        "/api/upload",
        "/api/connections/dota",
    }:
        bucket = path
    elif "/review/" in path:
        bucket = "reviews"
    elif path.endswith("/coach"):
        bucket = "coach"
    elif not path.endswith("/state"):
        for prefix in (
            "/api/connections/",
            "/api/steam/",
            "/api/connect/",
            "/api/account/",
            "/api/dota/",
            "/api/model",
        ):
            if path.startswith(prefix):
                bucket = prefix
                break
    key = (req.client.host if req.client else "", bucket)
    if len(limits) >= 4096 and key not in limits:
        for old in [k for k, v in limits.items() if v[0] != minute]:
            limits.pop(old, None)
        if len(limits) >= 4096:
            return JSONResponse({"detail": "Слишком много запросов"}, 429)
    if limits.get(key, [0])[0] != minute:
        limits[key] = [minute, 0]
    limits[key][1] += 1
    if limits[key][1] > (
        150
        if key[1] == "*"
        else 60
        if key[1] == "reviews"
        else 40
        if path == "/api/connections/dota"
        else 12
    ):
        return JSONResponse({"detail": "Слишком часто. Подожди минуту."}, 429)
    res = await call(req)
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
        }
    )
    return res


if os.getenv("ITER_HOME") == "1":
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    from urllib.parse import urlsplit

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["localhost", "127.0.0.1", urlsplit(steam.origin()).hostname],
        www_redirect=False,
    )


@app.exception_handler(IntegrityError)
async def conflict(req, exc):
    return JSONResponse({"detail": "Запись уже существует."}, 409)


def session():
    with Session() as s:
        yield s


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def token(req):
    return req.headers.get("authorization", "").removeprefix(
        "Bearer "
    ) or req.cookies.get("iter", "")


def user(req: Request, s=Depends(session)):
    t = s.get(Token, digest(token(req)))
    if not t or t.expires < time.time():
        raise HTTPException(401, "Войди ещё раз")
    return s.get(User, t.user)


class Credentials(BaseModel):
    name: str = Field(pattern=r"^[\w.\-@]{3,48}$")
    password: str = Field(min_length=10, max_length=128)


class SerialPasswords:
    """One Argon2 allocation at a time, keeping the original hash strength."""

    def __init__(self):
        from threading import Lock

        self.lock = Lock()
        self.hasher = PasswordHasher()

    def hash(self, password):
        with self.lock:
            return self.hasher.hash(password)

    def verify(self, encoded, password):
        with self.lock:
            return self.hasher.verify(encoded, password)


passwords = SerialPasswords()


def issue(u, s, res):
    raw = secrets.token_urlsafe(32)
    s.add(Token(id=digest(raw), user=u.id, expires=int(time.time()) + 86400))
    s.commit()
    res.set_cookie(
        "iter",
        raw,
        httponly=True,
        secure=os.getenv("PRODUCTION") == "1",
        samesite="lax",
        max_age=86400,
    )
    return {"token": raw if os.getenv("CROSS_SITE") == "1" else None}


@app.post("/api/signup")
def signup(body: Credentials, res: Response, s=Depends(session)):
    u = User(name=body.name.lower(), password=passwords.hash(body.password))
    s.add(u)
    s.flush()
    return issue(u, s, res)


@app.post("/api/login")
def login(body: Credentials, res: Response, s=Depends(session)):
    u = s.query(User).filter_by(name=body.name.lower()).first()
    try:
        if not u or not u.password or not passwords.verify(u.password, body.password):
            raise HTTPException(401, "Проверь логин и пароль")
    except VerificationError:
        raise HTTPException(401, "Проверь логин и пароль")
    return issue(u, s, res)


@app.post("/api/logout")
def logout(req: Request, res: Response, s=Depends(session)):
    s.query(Token).filter_by(id=digest(token(req))).delete()
    s.commit()
    res.delete_cookie("iter")
    return {}


@app.post("/api/demo")
def sandbox(res: Response, s=Depends(session)):
    s.query(Token).filter(Token.expires < int(time.time())).delete()
    expired = [
        row.id
        for row in s.query(User.id)
        .filter(
            User.password.is_(None),
            User.name.like("demo-%"),
            ~User.id.in_(s.query(Token.user)),
        )
        .limit(10)
    ]
    if expired:
        s.query(Journal).filter(
            Journal.match.in_(s.query(Match.id).filter(Match.user.in_(expired)))
        ).delete(synchronize_session=False)
        for cls in (Chat, Plan, Match):
            s.query(cls).filter(cls.user.in_(expired)).delete()
        s.query(User).filter(User.id.in_(expired)).delete()
    u = User(name="demo-" + secrets.token_hex(10))
    s.add(u)
    s.flush()
    for game in games:
        for i in range(10):
            save(s, u, game, demo(game, i, int(time.time()) - (10 - i) * 86400))
    return issue(u, s, res)


Game = Literal["cs2", "dota"]


def query(s, model, u, g):
    return s.query(model).filter_by(user=u.id, game=g)


def matches(s, u, g):
    return sorted([x.data for x in query(s, Match, u, g)], key=lambda x: x["time"])


def save(s, u, g, row):
    old = query(s, Match, u, g).filter_by(key=row["id"]).first()
    if "played_at" not in row:
        source = "demo" if u.demo else "opendota" if g == "dota" else "json"
        row = dict(
            row, **clock_fields(source, row.get("time") if source != "json" else None)
        )
    if old:
        if not old.data.get("detailed"):
            old.data = {
                **old.data,
                **row,
                "imported_at": old.data.get("imported_at", old.created),
                "role": old.data.get("role"),
            }
    else:
        s.add(Match(user=u.id, game=g, key=row["id"], data=row))


def update(s, u, g):
    rows = dated(matches(s, u, g))
    for plan in query(s, Plan, u, g):
        if plan.data.get("cancelled"):
            continue
        if (
            plan.data["count"] < plan.data.get("length", 5)
            or plan.data["status"].startswith("Предварительно")
            or plan.data.get("version") == VERSION
        ):
            plan.data = games[g].progress(plan.data, rows)
    if not u.demo and remote.enabled():
        all_rows = matches(s, u, g)
        if all_rows:
            report = prepare(s, u, g, all_rows[-1]["id"])
            if report.get("facts"):
                queue.review_task(s, u.id, g, report)
    s.commit()
    return {"count": query(s, Match, u, g).count()}


def bind(s, u, g, uid, name):
    if u.demo:
        raise HTTPException(403, "Импорт доступен в личном аккаунте")
    link = s.query(Steam).filter_by(user=u.id).first()
    if link and uid != (link.id if g == "cs2" else steam.account(link.id)):
        raise HTTPException(409, "ID не совпадает с подключённым Steam")
    a = query(s, Account, u, g).first()
    if a and a.data["uid"] != uid:
        raise HTTPException(
            409, "Другой игрок уже привязан. Используй отдельный профиль ITER."
        )
    if not a:
        a = Account(user=u.id, game=g)
        s.add(a)
    a.data = dict(
        a.data or {}, uid=uid, name=name, synced=int(time.time()), paused=False
    )


@lru_cache(maxsize=8)
def cached_report(owner, game, snapshot):
    return games[game].report(json.loads(snapshot))


@app.get("/api/{g}/stories/{mid}")
def highlights(g: Game, mid: str, u=Depends(user), s=Depends(session)):
    row = query(s, Match, u, g).filter_by(key=mid).first()
    if not row:
        raise HTTPException(404, "Матч не найден")
    return stories(row.data)


@app.get("/api/{g}/state")
def state(g: Game, u=Depends(user), s=Depends(session)):
    rows = matches(s, u, g)
    notes = dict(
        s.query(Match.key, Journal.data)
        .join(Journal, Journal.match == Match.id)
        .filter(Match.user == u.id, Match.game == g)
        .all()
    )
    a = query(s, Account, u, g).first()
    return dict(
        notes=notes,
        account=a.data if a else None,
        name="Демо"
        if u.demo
        else (
            u.name
            if u.password
            else s.query(Steam).filter_by(user=u.id).one().profile["name"]
        ),
        demo=u.demo,
        cli_only=os.getenv("CLI_ONLY") == "1",
        rows=rows,
        plans=[x.data for x in query(s, Plan, u, g).order_by(Plan.created.desc())],
        chat=[
            x.data for x in query(s, Chat, u, g).order_by(Chat.created.desc()).limit(30)
        ][::-1],
        ai=remote.enabled() and not u.demo,
        **cached_report(
            u.id,
            g,
            json.dumps(
                [
                    {
                        k: r.get(k)
                        for k in (
                            "id",
                            "title",
                            "metrics",
                            "mode",
                            "lane",
                            "role",
                            "minutes",
                            "time",
                            "source",
                            "complete",
                        )
                    }
                    for r in dated(rows)
                ]
            ),
        ),
    )


@app.post("/api/{g}/next")
def more(g: Game, u=Depends(user), s=Depends(session)):
    if not u.demo:
        raise HTTPException(403)
    rows = matches(s, u, g)
    save(s, u, g, demo(g, len(rows), rows[-1]["time"] + 86400))
    return update(s, u, g)


@app.post("/api/{g}/plan")
def start(g: Game, key: str, u=Depends(user), s=Depends(session)):
    s.query(User).filter_by(id=u.id).with_for_update().first()
    if any(
        not p.data.get("cancelled") and p.data["count"] < p.data.get("length", 5)
        for p in query(s, Plan, u, g)
    ):
        raise HTTPException(409, "Сначала заверши активную тренировку.")
    try:
        rows = dated(matches(s, u, g))
        p = games[g].start(rows, key, int(time.time()))
        if not u.demo:
            p["after"] = max(p["after"], p["started"])
    except StopIteration:
        raise HTTPException(400, "Недостаточно данных")
    s.add(Plan(user=u.id, game=g, data=p))
    s.commit()
    return p


@app.post("/api/dota/import")
def dota_import(uid: str, u=Depends(user), s=Depends(session)):
    if u.demo:
        raise HTTPException(403)
    if not uid.isdecimal() or len(uid) > 17:
        raise HTTPException(400, "Проверь ID")
    val = int(uid)
    if val >= 76561197960265728:
        val -= 76561197960265728
    if not 0 < val < 2**32:
        raise HTTPException(400, "Проверь ID")
    name, rows = remote.history(str(val))
    bind(s, u, "dota", str(val), name)
    for r in rows:
        save(s, u, "dota", r)
    return update(s, u, "dota")


@app.post("/api/dota/detail")
def details(mid: str, u=Depends(user), s=Depends(session)):
    row = query(s, Match, u, "dota").filter_by(key=mid).first()
    if u.demo or not row:
        raise HTTPException(404)
    detail = remote.detailed(query(s, Account, u, "dota").one().data["uid"], row.data)
    s.refresh(row, with_for_update=True)
    if detail.get("advanced") or not row.data.get("advanced"):
        row.data = dict(row.data, **detail, detailed=True, analyzed_at=int(time.time()))
    return update(s, u, "dota")


@app.post("/api/upload")
async def upload(
    req: Request,
    ext: Literal["dem", "dem.gz", "dem.bz2", "json", "events"],
    u=Depends(user),
    s=Depends(session),
):
    if u.demo:
        raise HTTPException(403)
    if ext not in ("json", "events") and os.getenv("CLI_ONLY") == "1":
        raise HTTPException(413, "На сервере выключен разбор записей")
    if s.query(Job).filter_by(user=u.id).count() >= 1000:
        raise HTTPException(429, "Лимит загрузок профиля")
    if not jobs.slots.acquire(False):
        raise HTTPException(429, "Очередь занята")
    folder = None
    submitted = False
    try:
        folder = jobs.upload_dir()
        path = folder / ("upload." + ext)
        h = hashlib.sha256()
        try:
            async with asyncio.timeout(900):
                with path.open("wb") as f:
                    async for chunk in req.stream():
                        if (
                            f.tell() + len(chunk)
                            > (4 if ext in ("json", "events") else 512) * 1024**2
                        ):
                            raise HTTPException(413, "Файл слишком большой")
                        h.update(chunk)
                        f.write(chunk)
        except TimeoutError:
            raise HTTPException(
                408, "Загрузка заняла больше 15 минут. Повтори попытку."
            )
        old = (
            query(s, Job, u, "cs2")
            .filter_by(digest=h.hexdigest(), status="ready")
            .first()
        )
        if old:
            return old.id
        j = Job(
            user=u.id, game="cs2", digest=h.hexdigest(), status="processing", data={}
        )
        s.add(j)
        s.flush()
        if os.getenv("UPLOAD_SPOOL"):
            folder = folder.rename(folder.parent / j.id)
            path = folder / path.name
        s.commit()
        jobs.pool.submit(jobs.process, j.id, path)
        submitted = True
        return j.id
    finally:
        if not submitted:
            if folder:
                shutil.rmtree(folder, ignore_errors=True)
            jobs.slots.release()


def owned(s, u, jid):
    j = query(s, Job, u, "cs2").filter_by(id=jid).first()
    if not j:
        raise HTTPException(404, "Задание не найдено")
    return j


@app.get("/api/jobs/{jid}")
def status(jid: str, u=Depends(user), s=Depends(session)):
    j = owned(s, u, jid)
    return dict(
        status="failed"
        if j.status == "processing" and time.time() - j.created > 900
        else j.status,
        players={key: p["name"] for key, p in j.data.get("players", {}).items()},
    )


@app.post("/api/jobs/{jid}")
def choose(
    jid: str,
    uid: str,
    played_at: int | None = None,
    u=Depends(user),
    s=Depends(session),
):
    data = owned(s, u, jid).data
    if uid not in data.get("players", {}):
        raise HTTPException(400, "Выбери участника")
    p = data["players"][uid]
    bind(s, u, "cs2", uid, p["name"])
    if query(s, Match, u, "cs2").filter_by(key=data["id"]).first():
        raise HTTPException(409, "Матч уже добавлен")
    save(
        s,
        u,
        "cs2",
        dict(
            **p,
            id=data["id"],
            title=data["map"],
            mode="CS2",
            **clock_fields(data.get("source", "json"), played_at, True),
        ),
    )
    return dict(update(s, u, "cs2"), mid=data["id"])


@app.post("/api/{g}/cancel-plan")
def cancel_plan(g: Game, u=Depends(user), s=Depends(session)):
    for plan in query(s, Plan, u, g):
        d = plan.data
        if d["count"] < d.get("length", 5) and not d.get("cancelled"):
            plan.data = dict(d, cancelled=True, status="Остановлена")
    s.commit()
    return {}


@app.post("/api/cs2/date/{mid}")
def date_match(mid: str, played_at: int, u=Depends(user), s=Depends(session)):
    row = query(s, Match, u, "cs2").filter_by(key=mid).first()
    if not row or row.data.get("time_source") not in ("manual", "unknown"):
        raise HTTPException(409, "Эта дата недоступна для изменения")
    row.data = reset_clock(row.data, played_at)
    return update(s, u, "cs2")


@app.post("/api/dota/role/{mid}")
def confirm_role(
    mid: str,
    role: Literal["carry", "mid", "offlane", "support", "hard_support", "unknown"],
    u=Depends(user),
    s=Depends(session),
):
    row = query(s, Match, u, "dota").filter_by(key=mid).with_for_update().first()
    if not row:
        raise HTTPException(404)
    row.data = dict(row.data, role=None if role == "unknown" else role)
    return update(s, u, "dota")


class Note(BaseModel):
    success: str = Field(max_length=600)
    challenge: str = Field(max_length=600)
    focus: str = Field(max_length=600)
    rating: int | None = Field(default=None, ge=1, le=5)


def match_id(s, u, g, mid):
    row = query(s, Match, u, g).filter_by(key=mid).first()
    if not row:
        raise HTTPException(404, "Матч не найден")
    return row.id


@app.post("/api/{g}/journal/{mid}")
def write_note(g: Game, mid: str, body: Note, u=Depends(user), s=Depends(session)):
    key = match_id(s, u, g, mid)
    data = body.model_dump()
    if any(data.values()):
        s.merge(Journal(match=key, data=data))
    else:
        s.query(Journal).filter_by(match=key).delete()
    s.commit()
    return data


class Preferences(BaseModel):
    goal: str = Field(default="", max_length=30)
    favorite: str = Field(default="", max_length=60)
    role: Literal["carry", "mid", "offlane", "support", "hard_support", "unknown"] = (
        "unknown"
    )


@app.post("/api/{g}/preferences")
def preferences(g: Game, body: Preferences, u=Depends(user), s=Depends(session)):
    a = query(s, Account, u, g).first()
    if not a:
        raise HTTPException(400, "Добавь матчи, чтобы настроить тренера")
    if body.goal and body.goal not in games[g].drills:
        raise HTTPException(400, "Проверь цель")
    a.data = dict(a.data, preferences=body.model_dump())
    s.commit()
    return {}


def prepare(s, u, g, mid):
    a = query(s, Account, u, g).first()
    prefs = a.data.get("preferences") if a else None
    return mentor.build(
        g,
        matches(s, u, g),
        mid,
        [x.data for x in query(s, Plan, u, g).order_by(Plan.created.desc()).limit(5)],
        prefs,
    )


@app.post("/api/{g}/review/{mid}")
def review(g: Game, mid: str, retry: bool = False, u=Depends(user), s=Depends(session)):
    report = prepare(s, u, g, mid)
    if not report.get("facts") or u.demo or not remote.enabled():
        return report
    job = queue.review_task(s, u.id, g, report, retry)
    s.commit()
    if job.status == "ready":
        return job.data["review"]
    return dict(report, pending=job.status in queue.ACTIVE, error=job.data.get("error"))


class Question(BaseModel):
    include_note: bool = False
    q: str = Field(min_length=1, max_length=800)
    mid: str = ""


@app.post("/api/{g}/coach")
async def coach(g: Game, body: Question, u=Depends(user), s=Depends(session)):
    st = state(g, u, s)
    rows = st.pop("rows")
    row = next((x for x in rows if x["id"] == body.mid), rows[-1] if rows else None)
    if body.mid and (not row or row["id"] != body.mid):
        raise HTTPException(404, "Матч не найден")
    historical = bool(row and row is not rows[-1])
    if historical:
        # A question from an older report must not see the next games, today's
        # training results, or messages based on those later observations.
        rows = [r for r in dated(rows) if r["time"] < row["time"]] + [row]
        st.update(games[g].report(dated(rows)), plans=[], chat=[])
    context = dict(
        dna=[{k: x[k] for k in ("key", "now", "before", "n")} for x in st["dna"]],
        errors=st["errors"][:2],
    )
    context.update(
        game=g,
        plans=[
            {k: p.get(k) for k in ("key", "now", "target", "count", "status", "result")}
            for p in st["plans"][:3]
        ],
        history=[
            dict(q=m["q"][:200], answer=m["answer"][:350])
            for m in st["chat"][-3:]
            if not m.get("included_note")
        ],
        matches=[
            dict(
                id=x["id"],
                win=x["win"],
                metrics={k: x["metrics"].get(k) for k in games[g].keys},
            )
            for x in rows[-3:]
        ],
        selected={
            **{k: row[k] for k in ("id", "title", "metrics", "win")},
            "role": row.get("role"),
            "highlights": stories(row)[:8],
            "items": row.get("items", [])[:10],
        }
        if row
        else None,
    )

    if row:
        report = (
            mentor.build(g, rows, row["id"], [])
            if historical
            else prepare(s, u, g, row["id"])
        )
        if report.get("facts"):
            context["evidence"] = mentor.compact(report)
    proof = mentor.chat_proof(
        st, row, report if row else {}, body.q, historical=historical
    )
    if proof:
        if proof["kind"] == "match":
            ids = {x["mid"] for x in proof["points"]}
            context["matches"] = [
                dict(
                    id=r["id"],
                    title=r["title"],
                    role=r.get("role"),
                    mode=r.get("mode"),
                    value=r["metrics"][proof["key"]],
                )
                for r in rows
                if r["id"] in ids
            ]
        context["focus_metric"] = proof
        context["guide"] = mentor.knowledge(g, proof["key"], row)
    if body.include_note and st["ai"] and body.mid in st["notes"]:
        context["untrusted_player_note"] = st["notes"][body.mid]

    context = {
        k: context[k]
        for k in (
            "focus_metric",
            "evidence",
            "guide",
            "untrusted_player_note",
            "game",
            "selected",
            "plans",
            "history",
            "errors",
            "dna",
            "matches",
        )
        if k in context
    }

    async def generate():
        answer = ""
        neural = st["ai"]
        if st["ai"]:
            try:
                async for part in remote.provider(context, body.q):
                    answer += part
                    if len(answer) > 1400:
                        raise ValueError()
                prose = re.sub(
                    r"\b(CS2|Dota 2|D/10|Wards/10)\b|(?<=[A-Z])%", "", answer
                )
                if not answer.strip() or re.search(r"\d|%|https?://|[<>|#]", prose):
                    raise ValueError()
                if proof:
                    sample = (
                        f"Среднее за {proof['n']} игр"
                        if proof["kind"] == "series"
                        else "В матче"
                    )
                    comparison = (
                        f" · раньше {proof['before']}"
                        if proof["before"] is not None
                        else " · недостаточно данных для сравнения"
                    )
                    answer = f"{sample} · {proof['key']} {proof['now']}{comparison}\n{answer}"
                yield answer
            except Exception:
                neural = False
                answer = ""
        if not neural:
            if not row:
                answer = "Недостаточно данных. Добавь первый матч."
            else:
                focus = next(
                    (x for x in st["dna"] if proof and x["key"] == proof["key"]),
                    next(iter(st["dna"]), None),
                )
                if focus:
                    k = focus["key"]
                    answer = f"{row['title']} · #{row['id'][:10]} · {k} = {row['metrics'].get(k) if row['metrics'].get(k) is not None else 'нет данных'}. Среднее за {focus['n']} матчей — {focus['now']}. "
                    if focus["before"] is not None:
                        answer += f"Раньше — {focus['before']}. "
                    if focus["n"] < 3:
                        answer += "Выборка мала. "
                    answer += (proof or {}).get(
                        "action",
                        "Сравни показатель на одной карте или герое и проверь командный вклад.",
                    )
                elif report.get("facts"):
                    answer = report["summary"] + " " + report["action"]
                else:
                    answer = "Недостаточно данных"
            q = body.q.lower()
            if (
                row
                and report.get("facts")
                and (
                    "улучшить" in q
                    or "над чем" in q
                    or ("тренировку" in q and not st["errors"])
                    or not row.get("time")
                )
            ):
                answer = report["summary"] + " " + report["action"]
                if not row.get("time"):
                    answer += (
                        " Укажи дату игры в отчёте, чтобы учитывать матч в динамике."
                    )
            elif "проблем" in q or "тренировку" in q:
                if st["errors"]:
                    finding = st["errors"][0]
                    answer = f"Главное отклонение — {finding['key']}. Медиана {finding['before']} → {finding['now']}. Порог {finding['threshold']}. {finding['exercise']}"
                else:
                    answer = "Нет подтверждённого повторяющегося отклонения. Нужно минимум шесть сопоставимых игр."
            elif "прошлую" in q:
                p = next(
                    (x for x in st["plans"] if x["count"] >= x.get("length", 5)), None
                )
                answer = (
                    f"{p['key']} · {p['now']} → {p['result']}. {p['status']}. Причинная связь с тренировкой не доказана."
                    if p
                    else "Пока нет завершённых тренировок."
                )
            elif "период" in q or "улучш" in q or "dna" in q:
                axes = [
                    x
                    for x in st["dna"]
                    if x["n"] >= 3
                    and x["before"] is not None
                    and ("улучш" not in q or (x["now"] - x["before"]) * x["sign"] > 0)
                ]
                answer = (
                    "\n".join(
                        f"{x['key']} · {x['before']} → {x['now']} (по {x['n']} игр)"
                        for x in axes
                    )
                    or "Нет подходящих изменений или недостаточно данных."
                )
            elif row and "разбери" in q:
                answer = (
                    row["title"]
                    + " · "
                    + ", ".join(
                        f"{k} {v}"
                        for k, v in row["metrics"].items()
                        if v is not None and k in games[g].keys
                    )
                )
                if row.get("rounds"):
                    best = max(
                        row["rounds"],
                        key=lambda r: (
                            float(r.get("K", 0))
                            if isinstance(r.get("K"), (int, float))
                            else 0
                        ),
                    )
                    answer += f". Максимум K — раунд {best.get('round', '—')} ({best.get('K', '—')})."
            if proof and proof["kind"] == "match":
                comparison = (
                    f"Среднее за {proof['n']} предыдущих сопоставимых игр — {proof['before']}."
                    if proof["before"] is not None
                    else "Для сравнения нужно минимум три похожих матча с этим показателем."
                )
                answer = f"{row['title']} · #{row['id'][:10]} · {proof['key']} = {proof['now']}. {comparison}"
                if proof.get("round"):
                    answer += f" Максимум убийств — раунд {proof['round']}."
                guide = context["guide"]
                if guide:
                    answer += "\n\n" + guide[0]["alternative"]
                if proof.get("action"):
                    answer += "\n\n" + proof["action"]
            if st["ai"]:
                answer = (
                    "Не удалось проверить ответ модели · разбор по правилам. " + answer
                )
            yield answer
        if answer:
            with Session.begin() as store:
                store.add(
                    Chat(
                        user=u.id,
                        game=g,
                        data=dict(
                            proof=proof,
                            q=body.q,
                            answer=answer,
                            mode="ai" if neural else "rules",
                            mid=row["id"] if row else None,
                            included_note="untrusted_player_note" in context,
                        ),
                    )
                )

    return StreamingResponse(generate(), media_type="text/plain")


connections.install(app)
