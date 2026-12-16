import os, time, secrets
from dotenv import load_dotenv
from sqlalchemy import (
    create_engine,
    Column,
    String,
    Integer,
    JSON,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()
url = os.getenv("DATABASE_URL") or "sqlite:///iter.db"
if url.startswith(("postgres://", "postgresql://")):
    url = "postgresql+psycopg://" + url.split("://", 1)[1]
pool = {"pool_size": 3, "max_overflow": 2} if url.startswith("postgresql+") else {}
db = create_engine(url, pool_pre_ping=True, hide_parameters=True, **pool)
Session = sessionmaker(db, expire_on_commit=False)
Base = declarative_base()


def pk():
    return Column(String, primary_key=True, default=lambda: secrets.token_hex(16))


def owner():
    return Column(String, ForeignKey("users.id"), index=True, nullable=False)


class User(Base):
    __tablename__ = "users"
    id = pk()
    name = Column(String, unique=True)
    password = Column(String)

    @property
    def demo(self):
        return self.password is None and self.name.startswith("demo-")


class Token(Base):
    __tablename__ = "sessions"
    id = pk()
    user = owner()
    expires = Column(Integer)


class Record:
    id = pk()
    user = owner()
    game = Column(String)
    data = Column(JSON)
    created = Column(Integer, default=lambda: int(time.time()))


class Match(Record, Base):
    __tablename__ = "matches"
    key = Column(String)
    __table_args__ = (UniqueConstraint("user", "game", "key"),)


class Account(Record, Base):
    __tablename__ = "accounts"
    __table_args__ = (UniqueConstraint("user", "game"),)


class Plan(Record, Base):
    __tablename__ = "plans"


class Chat(Record, Base):
    __tablename__ = "dialogs"


class Job(Record, Base):
    __tablename__ = "jobs"
    status = Column(String)
    digest = Column(String)


class Journal(Base):
    __tablename__ = "journal_entries"
    match = Column(String, ForeignKey("matches.id"), primary_key=True)
    data = Column(JSON, nullable=False)


class Steam(Base):
    __tablename__ = "steam"
    id = Column(String, primary_key=True)
    user = Column(String, ForeignKey("users.id"), unique=True, nullable=False)
    profile = Column(JSON)
    codes = Column(String)
    history = Column(JSON)
    checked = Column(Integer)


class Challenge(Base):
    __tablename__ = "challenges"
    id = pk()
    expires = Column(Integer, index=True)
    binding = Column(String)
    session = Column(String)
    purpose = Column(String)


class Task(Base):
    __tablename__ = "sync_tasks"
    id = pk()
    user = owner()
    game = Column(String, nullable=False)
    kind = Column(String, nullable=False)
    ref = Column(String, nullable=False)
    status = Column(String, nullable=False, index=True)
    data = Column(JSON, nullable=False)
    attempts = Column(Integer, nullable=False, default=0)
    due = Column(Integer, nullable=False, default=lambda: int(time.time()), index=True)
    lease = Column(String)
    __table_args__ = (UniqueConstraint("user", "game", "kind", "ref"),)
