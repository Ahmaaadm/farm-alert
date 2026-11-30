"""Database engine and small query helpers (SQLAlchemy 2, plain SQL)."""
from contextlib import contextmanager
from datetime import date
from typing import Any, Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

_engine: Engine | None = None
_SessionLocal: sessionmaker | None = None


def init_engine(url: str) -> Engine:
    """Create the engine once (called by create_app)."""
    global _engine, _SessionLocal
    _engine = create_engine(url, pool_pre_ping=True)
    _SessionLocal = sessionmaker(bind=_engine)
    return _engine


def engine() -> Engine:
    if _engine is None:
        raise RuntimeError("Database engine not initialised")
    return _engine


@contextmanager
def session_scope() -> Iterator[Session]:
    """A session that commits on success and rolls back on error."""
    assert _SessionLocal is not None, "Database engine not initialised"
    s = _SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def fetch_all(sql: str, **params: Any) -> list[dict]:
    with engine().connect() as conn:
        return [dict(r) for r in conn.execute(text(sql), params).mappings().all()]


def fetch_one(sql: str, **params: Any) -> dict | None:
    rows = fetch_all(sql, **params)
    return rows[0] if rows else None


def ym(d: date | None) -> str | None:
    """date -> 'YYYY-MM' (the API date format)."""
    return d.strftime("%Y-%m") if d else None


def month_date(month: str) -> date:
    """'YYYY-MM' -> first day of that month."""
    y, m = month.split("-")
    return date(int(y), int(m), 1)
