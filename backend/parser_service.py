"""Single-flight parser over a private Unix socket. No DB, API secrets or network."""

import os
from pathlib import Path
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile

EXTENSIONS = ("dem", "dem.gz", "dem.bz2")
MAX_FILE = 512 * 1024**2
MAX_REPORT = 4 * 1024**2


def request(address, path):
    ext = next(ext for ext in EXTENSIONS if path.name.endswith("." + ext))
    with socket.socket(socket.AF_UNIX) as conn, path.open("rb") as src:
        conn.settimeout(180)
        conn.connect(address)
        conn.sendall(bytes([EXTENSIONS.index(ext)]))
        conn.sendfile(src)
        conn.shutdown(socket.SHUT_WR)
        with conn.makefile("rb") as stream:
            data = stream.read(MAX_REPORT + 1)
        if not data or len(data) > MAX_REPORT:
            raise ValueError("Invalid response from parser")
        return data


def native(path, dest):
    subprocess.run(
        [
            sys.executable,
            str(Path(__file__).with_name("replay.py").resolve()),
            str(path),
            str(dest),
        ],
        timeout=150,
        check=True,
        cwd=path.parent,
        stderr=subprocess.DEVNULL,
        env=dict(
            ITER_WORKER="1",
            TMPDIR=str(path.parent),
            MEM_MB=os.getenv("PARSER_MB", "4096"),
            OPENBLAS_NUM_THREADS="1",
            RAYON_NUM_THREADS="4",
            POLARS_MAX_THREADS="2",
        ),
    )


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(30)
        with tempfile.TemporaryDirectory() as root:
            ext = EXTENSIONS[self.rfile.read(1)[0]]
            path = Path(root) / ("match." + ext)
            with path.open("wb") as target:
                while chunk := self.rfile.read(1024**2):
                    if target.tell() + len(chunk) > MAX_FILE:
                        return
                    target.write(chunk)
            dest = Path(root) / "report.json"
            native(path, dest)
            if dest.stat().st_size <= MAX_REPORT:
                with dest.open("rb") as report:
                    shutil.copyfileobj(report, self.wfile)


class LocalServer(socketserver.UnixStreamServer):
    def handle_error(self, request, client_address):
        print("Replay rejected", file=sys.stderr)


if __name__ == "__main__":
    address = os.environ["PARSER_SOCKET"]
    Path(address).unlink(missing_ok=True)
    os.umask(0o077)
    with LocalServer(address, Handler) as server:
        server.serve_forever()
