import os, shutil, tempfile
from . import parser_service
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
from pydantic import BaseModel, Field, ConfigDict, model_validator
from .db import Job, Session

pool = ThreadPoolExecutor(1)
slots = BoundedSemaphore(3)


class Participant(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    name: str = Field(max_length=128)
    metrics: dict[str, float | None] = Field(max_length=64)
    rounds: list[dict[str, int | float | str]] = Field(max_length=100)
    weapons: dict[str, int] = Field(max_length=128)
    win: bool | None
    minutes: float | None = Field(default=None, ge=0, le=1440)
    complete: bool | None = None

    @model_validator(mode="after")
    def bound_fields(self):
        for row in [self.metrics, self.weapons, *self.rounds]:
            if len(row) > 64 or any(
                len(k) > 40
                or (
                    len(v) > 16
                    if isinstance(v, str)
                    else v is not None and abs(v) > 10000000
                )
                for k, v in row.items()
            ):
                raise ValueError("Field out of bounds")
        return self


class Replay(BaseModel):
    version: int = Field(ge=1, le=1)
    id: str = Field(pattern="^[0-9a-f]{64}$")
    map: str = Field(max_length=100)
    players: dict[str, Participant] = Field(min_length=1, max_length=64)


def parse_file(path):
    root = path.parent
    if path.suffix == ".events":
        from .browser import Projection

        result = Projection.model_validate_json(path.read_bytes()).report()
        return dict(Replay.model_validate(result).model_dump(), source="browser")
    binary = path.suffix != ".json"
    if binary:
        dest = root / "result.json"
        address = os.getenv("PARSER_SOCKET")
        if address:
            dest.write_bytes(parser_service.request(address, path))
        else:
            parser_service.native(path, dest)
        path = dest
    if path.stat().st_size > 4 * 1024**2:
        raise ValueError()
    data = Replay.model_validate_json(path.read_bytes()).model_dump()
    data["source"] = "dem" if binary else "json"
    if not all(
        x.isdecimal() and len(x) <= 20 and "ADR" in p["metrics"]
        for x, p in data["players"].items()
    ):
        raise ValueError()
    return data


def process(jid, path):
    root = path.parent
    try:
        try:
            data = parse_file(path)
        except Exception:
            data = {}
        with Session.begin() as s:
            j = s.get(Job, jid)
            if j is not None:
                j.status = "ready" if data else "failed"
                j.data = data
        # Keep the original in the spool until PostgreSQL confirms the commit.
        shutil.rmtree(root, ignore_errors=True)
    finally:
        slots.release()


def upload_dir():
    return Path(tempfile.mkdtemp(dir=os.getenv("UPLOAD_SPOOL")))


def recover():
    """Only one API process owns the persistent spool. Never trust a DB path."""
    if not os.getenv("UPLOAD_SPOOL"):
        return
    root = Path(os.environ["UPLOAD_SPOOL"])
    pending = []
    with Session.begin() as s:
        for j in s.query(Job).filter_by(status="processing"):
            folder = root / j.id
            if folder.parent != root or not j.id.isalnum():
                continue
            files = [
                p
                for p in folder.glob("upload.*")
                if p.name
                in {
                    "upload.dem",
                    "upload.dem.gz",
                    "upload.dem.bz2",
                    "upload.json",
                    "upload.events",
                }
            ]
            if len(files) != 1 or len(pending) >= 3:
                j.status = "failed"
                continue
            import time

            j.created = int(time.time())
            pending.append((j.id, files[0]))
    keep = {p.parent for _, p in pending}
    for path in root.iterdir():
        if (
            path.is_dir()
            and path not in keep
            and (
                path.name.startswith("tmp")
                or (len(path.name) == 32 and path.name.isalnum())
            )
        ):
            shutil.rmtree(path, ignore_errors=True)
    for jid, path in pending:
        slots.acquire()
        pool.submit(process, jid, path)
