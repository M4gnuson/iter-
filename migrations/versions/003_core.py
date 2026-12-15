"""Preserve original imports. Do not treat legacy CS2 import dates as play dates."""

from alembic import op
import sqlalchemy as sa

revision = "003"
down_revision = "002"


def upgrade():
    op.create_table(
        "sync_tasks",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column(
            "user", sa.String, sa.ForeignKey("users.id"), nullable=False, index=True
        ),
        sa.Column("game", sa.String, nullable=False),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("ref", sa.String, nullable=False),
        sa.Column("status", sa.String, nullable=False, index=True),
        sa.Column("data", sa.JSON, nullable=False),
        sa.Column("attempts", sa.Integer, nullable=False),
        sa.Column("due", sa.Integer, nullable=False, index=True),
        sa.Column("lease", sa.String),
        sa.UniqueConstraint("user", "game", "kind", "ref"),
    )
    conn = op.get_bind()
    meta = sa.MetaData()
    users = sa.Table("users", meta, autoload_with=conn)
    matches = sa.Table("matches", meta, autoload_with=conn)
    demos = set(
        conn.scalars(
            sa.select(users.c.id).where(
                users.c.password.is_(None), users.c.name.like("demo-%")
            )
        )
    )
    last = ""
    while True:
        batch = (
            conn.execute(
                sa.select(matches)
                .where(matches.c.id > last)
                .order_by(matches.c.id)
                .limit(100)
            )
            .mappings()
            .all()
        )
        if not batch:
            break
        for row in batch:
            last = row["id"]
            d = row["data"]
            source = (
                "demo"
                if row["user"] in demos
                else "opendota"
                if row["game"] == "dota"
                else "legacy"
            )
            played = d.get("time") if source != "legacy" else None
            d.update(
                source=source,
                played_at=played,
                time=played or 0,
                imported_at=row["created"],
                analyzed_at=None,
                time_source=source if played else "unknown",
                time_confidence="high"
                if source == "opendota" and played
                else "unknown",
            )
            conn.execute(matches.update().where(matches.c.id == last).values(data=d))


def downgrade():
    raise RuntimeError("Restore a pre-upgrade backup")
