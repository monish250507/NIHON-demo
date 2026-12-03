from __future__ import annotations

from importlib import import_module
from typing import Iterator

from sqlmodel import Session, SQLModel, create_engine

from .core.config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)


def _add_missing_columns() -> None:
    """Tiny SQLite migration: new nullable columns on existing tables (create_all never alters tables)."""
    if not settings.database_url.startswith("sqlite"):
        return
    with engine.begin() as conn:
        for table in SQLModel.metadata.sorted_tables:
            have = {r[1] for r in conn.exec_driver_sql(f"PRAGMA table_info({table.name})")}
            if not have:
                continue
            for col in table.columns:
                if col.name not in have and col.nullable:
                    conn.exec_driver_sql(f"ALTER TABLE {table.name} ADD COLUMN {col.name} {col.type.compile(engine.dialect)}")


def init_db() -> None:
    import_module(f"{__package__}.models")  # importing the module registers the tables

    SQLModel.metadata.create_all(engine)
    _add_missing_columns()


def get_session() -> Iterator[Session]:
    with Session(engine) as s:
        yield s
