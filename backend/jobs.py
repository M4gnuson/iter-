import os, subprocess, sys, shutil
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
        env = dict(
            ITER_WORKER="1",
            TMPDIR=str(root),
            MEM_MB=os.getenv("PARSER_MB", "4096"),
            OPENBLAS_NUM_THREADS="1",
            RAYON_NUM_THREADS="2",
            POLARS_MAX_THREADS="2",
        )
        subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("replay.py").resolve()),
                str(path),
                str(dest),
            ],
            timeout=150,
            check=True,
            env=env,
            cwd=root,
            stderr=subprocess.DEVNULL,
        )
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
        data = parse_file(path)
    except Exception:
        data = {}
    finally:
        shutil.rmtree(root, ignore_errors=True)
        slots.release()
    with Session.begin() as s:
        j = s.get(Job, jid)
        if j is None:
            return
        j.status = "ready" if data else "failed"
        j.data = data
