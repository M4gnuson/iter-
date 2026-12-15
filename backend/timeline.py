import time
from fastapi import HTTPException


def clock_fields(source, played=None, manual=False):
    now = int(time.time())
    if played is not None and (
        played < 1672531200 and manual or played > now + 300 and source != "demo"
    ):
        raise HTTPException(422, "Проверь дату матча")
    return dict(
        time=played or 0,
        played_at=played,
        source=source,
        imported_at=now,
        analyzed_at=now,
        time_source="manual" if manual and played else source if played else "unknown",
        time_confidence="user"
        if manual and played
        else "high"
        if played and source in ("opendota", "gc")
        else "unknown",
    )


def dated(rows):
    return [r for r in rows if r.get("played_at", r.get("time")) is not None]


def reset_clock(row, played):
    fields = clock_fields(row["source"], played, True)
    return dict(
        row,
        **{k: v for k, v in fields.items() if k not in ("imported_at", "analyzed_at")},
    )
