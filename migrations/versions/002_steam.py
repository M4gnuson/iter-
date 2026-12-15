from alembic import op
import sqlalchemy as sa

revision = "002"
down_revision = "001"


def upgrade():
    op.create_table(
        "steam",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column(
            "user", sa.String, sa.ForeignKey("users.id"), unique=True, nullable=False
        ),
        sa.Column("profile", sa.JSON),
        sa.Column("codes", sa.String),
        sa.Column("history", sa.JSON),
        sa.Column("checked", sa.Integer),
    )
    op.create_table(
        "challenges",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("expires", sa.Integer, index=True),
        sa.Column("binding", sa.String),
        sa.Column("session", sa.String),
        sa.Column("purpose", sa.String),
    )


def downgrade():
    raise RuntimeError("Restore backup to avoid losing Steam accounts")
