"""Private service session. Only a URL from a matching GC message may reach the downloader."""

import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import time
from urllib.parse import urlsplit


class Pending(Exception):
    pass


class Unavailable(Exception):
    pass


class NotProvisioned(Unavailable):
    """Retry recent discoveries once the owner configures the service."""


def configured():
    return bool(
        os.getenv("GC_REFRESH_TOKEN")
        and os.getenv("GC_STEAM_ID")
        and os.getenv("CLI_ONLY") != "1"
        and os.getenv("SERVER_REPLAYS") == "1"
    )


def lookup(code, player):
    if not configured():
        raise NotProvisioned("Сервис Steam не подключён. Загрузи запись вручную.")
    if player == os.environ["GC_STEAM_ID"]:
        raise Unavailable("Для этой записи нужен резервный импорт")
    request = dict(
        code=code,
        service=os.environ["GC_STEAM_ID"],
        player=player,
        refresh=os.environ["GC_REFRESH_TOKEN"],
    )
    r = subprocess.run(
        ["node", "index.cjs"],
        cwd=Path(__file__).resolve().parents[1] / "gc",
        env={"PATH": os.environ["PATH"]},
        input=json.dumps(request),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
        timeout=55,
    )
    if r.returncode == 3:
        raise Unavailable("Проверь отдельную сервисную сессию Steam")
    if r.returncode:
        raise Pending()
    data = json.loads(r.stdout)
    if not data.get("url"):
        raise Pending()
    return data


def download(url, dest):
    if not isinstance(url, str) or not re.fullmatch(
        r"https?://replay[0-9]{1,6}\.valve\.net/730/[0-9_]{8,80}\.dem(?:\.bz2)?", url
    ):
        raise Unavailable("Адрес записи не поддерживается")
    p = urlsplit(url)
    secure = p.scheme == "https"
    if not secure and os.getenv("ALLOW_VALVE_HTTP") != "1":
        # Keep the exact host and path provided by GC and try TLS. Never downgrade.
        secure = True
    port = 443 if secure else 80
    # Resolve once, reject reserved ranges and pin the TCP connection to that answer.
    ip = socket.getaddrinfo(p.hostname, port, socket.AF_INET, socket.SOCK_STREAM)[0][4][
        0
    ]
    addr = ipaddress.ip_address(ip)
    if not addr.is_global or addr.is_multicast:
        raise Unavailable("Недоступный адрес")
    conn = http.client.HTTPConnection(ip, port, timeout=12)
    start = time.monotonic()
    try:
        conn.connect()
        if secure:
            conn.sock = ssl.create_default_context().wrap_socket(
                conn.sock, server_hostname=p.hostname
            )
        conn.request(
            "GET", p.path, headers={"Host": p.hostname, "Accept-Encoding": "identity"}
        )
        res = conn.getresponse()
        if res.status == 404:
            raise Pending()
        if res.status in (403, 410):
            raise Unavailable("Запись удалена или срок хранения истёк")
        if res.status != 200:
            raise OSError()
        target = dest / ("game.dem.bz2" if p.path.endswith(".bz2") else "game.dem")
        cap = min(512, int(os.getenv("REPLAY_MB", "256"))) * 1024**2
        if res.length is not None and res.length > cap:
            raise Unavailable("Запись больше лимита сервера")
        with target.open("xb") as f:
            while chunk := res.read1(256 * 1024):
                if time.monotonic() - start > 120:
                    raise TimeoutError()
                if f.tell() + len(chunk) > cap:
                    raise Unavailable("Запись больше лимита сервера")
                f.write(chunk)
        if res.length:
            raise OSError()
        return target
    finally:
        conn.close()
