"""ITER Connect. Local file conversion and optional one-shot upload."""

import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
from urllib.parse import urlsplit


def folder():
    steam = (
        Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Steam"
    )
    replays = (
        steam / "steamapps/common/Counter-Strike Global Offensive/game/csgo/replays"
    )
    return replays if replays.is_dir() else Path.home()


def convert(path, dest):
    from backend.replay import parse

    data = parse(str(path))
    target = Path(dest) / (Path(path).name + "." + data["id"][:10] + ".iter.json")
    target.write_text(json.dumps(data, allow_nan=False), encoding="utf-8")


def upload(url, ticket, file):
    import httpx

    p = urlsplit(url)
    if (
        not p.hostname
        or p.username
        or p.path not in ("", "/")
        or p.query
        or p.fragment
        or (
            p.scheme != "https"
            and not (p.scheme == "http" and p.hostname in ("localhost", "127.0.0.1"))
        )
    ):
        return "Нужен HTTPS-адрес сервиса без пути"
    if file.stat().st_size > 4 * 1024**2:
        return "JSON больше 4 МиБ"
    r = httpx.post(
        url.rstrip("/") + "/api/connect/import",
        content=file.read_bytes(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Connect " + ticket,
        },
        timeout=60,
        follow_redirects=False,
    )
    return {
        200: "Импорт завершён",
        400: "В матче нет твоего SteamID",
        409: "Матч уже есть или профиль занят",
        403: "Код истёк или отозван",
    }.get(r.status_code, "Ошибка сервера " + str(r.status_code))


def main():
    import tkinter as tk
    from tkinter import filedialog, ttk, messagebox

    app = tk.Tk()
    app.title("ITER Connect")
    app.geometry("590x490")
    box = ttk.Frame(app, padding=28)
    box.pack(fill="both", expand=True)
    ttk.Label(box, text="ITER  /  CONNECT", font=("Segoe UI", 24, "bold")).pack(
        anchor="w"
    )
    ttk.Label(box, text="Выбери свои записи CS2 и папку для экспорта JSON.").pack(
        anchor="w", pady=12
    )
    bar = ttk.Progressbar(box)
    status = tk.StringVar(value="Ожидание файлов")
    events = queue.Queue()

    def process(files, dest):
        bad = 0
        cmd = (
            [sys.executable]
            if getattr(sys, "frozen", False)
            else [sys.executable, str(Path(__file__).resolve())]
        )
        for i, path in enumerate(files):
            events.put((i, Path(path).name))
            try:
                subprocess.run([*cmd, "--parse", path, dest], timeout=300, check=True)
            except (subprocess.SubprocessError, OSError):
                bad += 1
        events.put((len(files), f"Сохранено — {len(files) - bad}. Ошибок — {bad}"))
        events.put(None)

    def choose():
        files = filedialog.askopenfilenames(
            initialdir=folder(), filetypes=[("CS2", "*.dem *.dem.gz *.dem.bz2")]
        )
        if files and (dest := filedialog.askdirectory()):
            bar.configure(maximum=len(files), value=0)
            start(process, files, dest)

    def send(url, token, file):
        try:
            result = upload(url, token, file)
        except Exception:
            result = "Проверь адрес сервиса и подключение"
        events.put((1, result))
        events.put(None)

    def submit():
        url = host.get().strip()
        token = secret.get().strip()
        if not url or not token:
            status.set("Введи адрес и одноразовый код из настроек ITER")
            return
        path = filedialog.askopenfilename(filetypes=[("ITER JSON", "*.json")])
        if path and messagebox.askyesno(
            "Отправить JSON?",
            f"Код и данные всех участников матча будут отправлены на {url}. Проверь адрес.",
        ):
            secret.delete(0, "end")
            bar.configure(maximum=1, value=0)
            start(send, url, token, Path(path))

    def start(fn, *args):
        for btn in (pick, push):
            btn.configure(state="disabled")
        status.set("Обработка…")
        threading.Thread(target=fn, args=args, daemon=True).start()

    def poll():
        while not events.empty():
            item = events.get()
            if item is None:
                for btn in (pick, push):
                    btn.configure(state="normal")
            else:
                bar.configure(value=item[0])
                status.set(item[1])
        app.after(120, poll)

    pick = ttk.Button(box, text="Выбрать записи и экспортировать", command=choose)
    pick.pack(fill="x")
    bar.pack(fill="x", pady=12)
    ttk.Label(box, textvariable=status, wraplength=490).pack(anchor="w")
    ttk.Separator(box).pack(fill="x", pady=18)
    ttk.Label(box, text="Необязательно · адрес ITER с https:// и одноразовый код").pack(
        anchor="w"
    )
    host = ttk.Entry(box)
    secret = ttk.Entry(box, show="*")
    for w in (host, secret):
        w.pack(fill="x", pady=6)
    push = ttk.Button(box, text="Отправить один JSON в ITER", command=submit)
    push.pack(fill="x", pady=6)
    poll()
    app.mainloop()


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--parse":
        convert(sys.argv[2], sys.argv[3])
    else:
        main()
