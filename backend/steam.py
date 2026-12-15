"""Steam OpenID direct verification, fixed-endpoint Web API clients."""

import base64, hashlib, os, re, secrets, time, json
from urllib.parse import urlencode, urlsplit
from datetime import datetime
import httpx
from fastapi import HTTPException
from cryptography.fernet import Fernet, InvalidToken
from .db import Challenge

ENDPOINT = "https://steamcommunity.com/openid/login"
NS = "http://specs.openid.net/auth/2.0"
BASE = 76561197960265728
CODE = r"CSGO(?:-[a-zA-Z0-9]{5}){5}"
PROD = os.getenv("PRODUCTION") == "1"
COOKIE = "__Host-iter-openid" if PROD else "iter-openid"


def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()


def account(uid):
    if not re.fullmatch(r"[0-9]{17}", uid) or not 0 < int(uid) - BASE < 2**32:
        raise HTTPException(400, "Недопустимый SteamID64")
    return str(int(uid) - BASE)


def origin():
    url = (
        os.getenv("PUBLIC_URL")
        or os.getenv("RENDER_EXTERNAL_URL")
        or ("" if PROD else "http://localhost:3000")
    ).rstrip("/")
    p = urlsplit(url)
    if (
        not p.hostname
        or p.username
        or p.path
        or p.query
        or p.fragment
        or (
            p.scheme != "https"
            and not (
                not PROD
                and p.scheme == "http"
                and p.hostname in ["localhost", "127.0.0.1"]
            )
        )
        or os.getenv("CROSS_SITE") == "1"
    ):
        raise HTTPException(503, "Для Steam настройте единый PUBLIC_URL")
    return url


def callback(state):
    return origin() + "/api/steam/callback?state=" + state


def begin(s, res, purpose, sid):
    state = secrets.token_urlsafe(32)
    secret = secrets.token_urlsafe(32)
    s.query(Challenge).filter(Challenge.expires < int(time.time())).delete()
    s.add(
        Challenge(
            id=digest(state),
            expires=int(time.time()) + 600,
            binding=digest(secret),
            session=sid,
            purpose=purpose,
        )
    )
    selector = NS + "/identifier_select"
    params = {
        "ns": NS,
        "mode": "checkid_setup",
        "realm": origin() + "/",
        "return_to": callback(state),
        "identity": selector,
        "claimed_id": selector,
    }
    s.commit()
    res.set_cookie(
        COOKIE, secret, httponly=True, secure=PROD, samesite="lax", max_age=600
    )
    return {
        "url": ENDPOINT + "?" + urlencode({"openid." + k: v for k, v in params.items()})
    }


def check_signature(fields):
    try:
        r = httpx.post(
            ENDPOINT, data={**fields, "openid.mode": "check_authentication"}, timeout=10
        )
        return r.status_code == 200 and [
            x.strip() for x in r.text.splitlines() if x.startswith("is_valid:")
        ] == ["is_valid:true"]
    except httpx.HTTPError:
        raise HTTPException(503, "Steam недоступен")


def verify(req, s, sid):
    bad = HTTPException(400, "Steam не подтвердил вход")
    q = req.query_params
    state = q.get("state", "")
    if len(q) != len(q.multi_items()) or len(req.url.query) > 8192 or not state:
        raise bad
    now = int(time.time())
    row = s.get(Challenge, digest(state))
    if (
        not row
        or row.expires < now
        or row.session != sid
        or not secrets.compare_digest(row.binding, digest(req.cookies.get(COOKIE, "")))
    ):
        raise bad
    purpose = row.purpose
    if s.query(Challenge).filter_by(id=row.id).delete() != 1:
        raise bad
    s.commit()
    fields = {k: v for k, v in q.items() if k.startswith("openid.")}

    def get(k):
        return fields.get("openid." + k, "")

    signed = set(get("signed").split(","))
    required = {
        "op_endpoint",
        "claimed_id",
        "identity",
        "return_to",
        "response_nonce",
        "assoc_handle",
    }
    if (
        get("ns") != NS
        or get("mode") != "id_res"
        or get("op_endpoint") != ENDPOINT
        or get("return_to") != callback(state)
        or not required <= signed
        or not all(get(k) for k in required | {"sig"})
    ):
        raise bad
    m = re.fullmatch(
        r"https://steamcommunity\.com/openid/id/([0-9]{17})", get("claimed_id")
    )
    if not m or get("identity") != m[0]:
        raise bad
    account(m[1])
    nonce = get("response_nonce")
    try:
        stamp = datetime.fromisoformat(nonce[:20]).timestamp()
    except (ValueError, OverflowError, OSError):
        raise bad
    if (
        not 20 < len(nonce) <= 255
        or nonce[19] != "Z"
        or abs(now - stamp) > 300
        or not check_signature(fields)
    ):
        raise bad
    s.add(Challenge(id=digest("nonce:" + nonce), purpose="nonce", expires=now + 660))
    s.flush()
    return purpose, m[1]


def profile(uid):
    key = os.getenv("STEAM_API_KEY")
    if key:
        try:
            r = httpx.get(
                "https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/",
                params={"key": key, "steamids": uid},
                timeout=5,
            )
            p = r.json()["response"]["players"][0]
            if p["steamid"] == uid:
                avatar = p.get("avatarfull", "")
                return dict(
                    name=p["personaname"][:80],
                    avatar=avatar
                    if re.fullmatch(
                        r"https://avatars\.(?:steamstatic\.com|akamai\.steamstatic\.com)/[a-fA-F0-9_]+full\.jpg",
                        avatar,
                    )
                    else None,
                )
        except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError):
            pass
    return dict(name="Steam · " + uid[-6:], avatar=None)


def cipher():
    try:
        raw = os.environ["STEAM_ENCRYPTION_KEY"]
        # Render Blueprint generateValue provides 256 random bits as hex.
        if re.fullmatch(r"[a-fA-F0-9]{64}", raw):
            return Fernet(base64.urlsafe_b64encode(bytes.fromhex(raw)))
        return Fernet(raw)
    except (ValueError, KeyError):
        raise HTTPException(503, "Не настроен ключ шифрования")


def next_code(uid, auth, known):
    key = os.getenv("STEAM_API_KEY")
    if not key:
        raise HTTPException(503, "Нет серверного ключа Steam Web API")
    for attempt in range(3):
        try:
            r = httpx.get(
                "https://api.steampowered.com/ICSGOPlayers_730/GetNextMatchSharingCode/v1/",
                params=dict(key=key, steamid=uid, steamidkey=auth, knowncode=known),
                timeout=7,
            )
            if r.status_code in (401, 403):
                raise HTTPException(
                    403, "Проверь код доступа, разрешения и ключ Steam API"
                )
            if r.status_code in (400, 404, 412):
                raise HTTPException(
                    400, "Проверь последний код матча и срок его действия"
                )
            if r.status_code == 202:
                return None
            if r.status_code == 200:
                code = r.json()["result"]["nextcode"]
                if code == "n/a":
                    return None
                if isinstance(code, str) and re.fullmatch(CODE, code):
                    return code
                raise HTTPException(502, "Неожиданный формат кода Steam")
            if r.status_code == 429 and attempt == 2:
                raise HTTPException(429, "Лимит Steam, повтори позже")
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            pass
        if attempt < 2:
            time.sleep(0.4 * 2**attempt)
    raise HTTPException(502, "Steam недоступен. Повтори обновление.")


def scan(s, link, setup):
    box = cipher()
    if setup:
        auth, known = setup
    elif link.codes:
        try:
            auth, known = json.loads(box.decrypt(link.codes.encode()))
        except InvalidToken:
            raise HTTPException(409, "Подключи коды повторно")
    else:
        raise HTTPException(400, "Сначала подключи коды")
    from .tasks import enqueue

    def remember(code):
        enqueue(
            s,
            link.user,
            "cs2",
            "replay",
            digest(code),
            dict(code=box.encrypt(code.encode()).decode()),
        )

    if setup:
        remember(known)
    seen = list(link.history or [])
    added = 0
    for _ in range(5):
        code = next_code(link.id, auth, known)
        if not code:
            break
        ref = digest(code)
        if ref in seen or code == known:
            break
        known = code
        remember(code)
        seen.append(ref)
        added += 1
        time.sleep(0.25)
    encrypted = box.encrypt(json.dumps([auth, known]).encode()).decode()
    # Don't revive an integration if it was revoked while Steam was responding.
    from .db import Steam

    if (
        s.query(Steam)
        .filter_by(user=link.user, id=link.id, codes=link.codes)
        .update(
            dict(codes=encrypted, checked=int(time.time()), history=seen),
            synchronize_session=False,
        )
        != 1
    ):
        raise HTTPException(409, "Подключение изменилось")
    s.commit()
    return dict(added=added)
