"""Engine/session creation.

The repository layer is plain SQLAlchemy/SQLModel, so the same code runs on SQLite
(local, single-file, the brief's one-command default) or Postgres (RDS, for AWS)
— only the engine URL differs. `create_db_engine` accepts either a SQLite path or a
full SQLAlchemy URL (e.g. ``postgresql+psycopg://…``). `":memory:"` (shared static
pool) is used by tests so each suite gets an isolated, fast database.
"""

from __future__ import annotations

from sqlalchemy import Engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

# Import tables so SQLModel.metadata knows about them before create_all.
from yuno.infrastructure.sqlite import tables as _tables  # noqa: F401


def create_db_engine(url_or_path: str = "yuno.db", echo: bool = False) -> Engine:
    if "://" in url_or_path:
        # A full SQLAlchemy URL — e.g. Postgres on RDS. pool_pre_ping survives
        # RDS dropping idle connections behind a long-lived Fargate task.
        return create_engine(url_or_path, echo=echo, pool_pre_ping=True)
    if url_or_path == ":memory:":
        return create_engine(
            "sqlite://",
            echo=echo,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    return create_engine(
        f"sqlite:///{url_or_path}", echo=echo, connect_args={"check_same_thread": False}
    )


def init_db(engine: Engine) -> None:
    SQLModel.metadata.create_all(engine)


def session_factory(engine: Engine):  # type: ignore[no-untyped-def]
    def _make() -> Session:
        return Session(engine)

    return _make
