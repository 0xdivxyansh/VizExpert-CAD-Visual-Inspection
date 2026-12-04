"""SQLite / PostgreSQL database engine and session management."""

from __future__ import annotations

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Base ORM class."""


_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

engine = create_engine(
    settings.database_url,
    connect_args=_connect_args,
    future=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def init_db() -> None:
    """Create tables if missing and apply lightweight non-destructive column migrations."""
    from app.models import inspection  # noqa: F401

    Base.metadata.create_all(bind=engine)

    # Non-destructive migration for existing local databases missing session_id
    insp = inspect(engine)
    with engine.begin() as conn:
        for table_name in ("inspections", "app_settings"):
            if table_name in insp.get_table_names():
                cols = {c["name"] for c in insp.get_columns(table_name)}
                if "session_id" not in cols:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN session_id VARCHAR(64) DEFAULT 'local'"))


def get_db():
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
