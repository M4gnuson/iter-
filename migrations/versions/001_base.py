"""Existing pilot schema. Adopt only compatible tables."""

from alembic import op
import sqlalchemy as sa

revision = "001"
down_revision = None


def upgrade():
    inspect = sa.inspect(op.get_bind())

    def create(name, *cols, unique=None):
        if inspect.has_table(name):
            if not {c.name for c in cols} <= {
                c["name"] for c in inspect.get_columns(name)
            }:
                raise RuntimeError("Unexpected schema: " + name)
            return
        op.create_table(
            name, *cols, *([sa.UniqueConstraint(*unique)] if unique else [])
        )
        if "user" in [c.name for c in cols]:
            op.create_index("ix_" + name + "_user", name, ["user"])

    def key():
        return sa.Column("id", sa.String, primary_key=True)

    def user():
        return sa.Column("user", sa.String, sa.ForeignKey("users.id"), nullable=False)

    create(
        "users",
        key(),
        sa.Column("name", sa.String, unique=True),
        sa.Column("password", sa.String),
    )
    create("sessions", key(), user(), sa.Column("expires", sa.Integer))
    for name in ["matches", "accounts", "plans", "dialogs", "jobs"]:
        extra = {"matches": ["key"], "jobs": ["status", "digest"]}.get(name, [])
        create(
            name,
            key(),
            user(),
            sa.Column("game", sa.String),
            sa.Column("data", sa.JSON),
            sa.Column("created", sa.Integer),
            *[sa.Column(k, sa.String) for k in extra],
            unique={
                "matches": ["user", "game", "key"],
                "accounts": ["user", "game"],
            }.get(name),
        )
    create(
        "journal_entries",
        sa.Column("match", sa.String, sa.ForeignKey("matches.id"), primary_key=True),
        sa.Column("data", sa.JSON, nullable=False),
    )


def downgrade():
    raise RuntimeError("Restore backup instead of deleting player data")
