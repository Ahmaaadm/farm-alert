"""The connection to the PostgreSQL database.

- connect(url) is called once when the app starts (see __init__.py).
- db() gives the "session" of the current request: we use it to read and save rows,
  for example  db().get(User, 3)  or  db().add(farm); db().commit().
- At the end of every request the session is closed by itself (close_session).

The tables themselves are described in models.py.
"""
from datetime import date

from flask import g
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

_engine: Engine | None = None
_make_session: sessionmaker | None = None


def connect(url: str) -> None:
    """Open the connection pool (once, when the app starts)."""
    global _engine, _make_session
    _engine = create_engine(url, pool_pre_ping=True)        # pre_ping: reconnect if the database restarted
    # expire_on_commit=False: rows stay readable after commit (we often send them back as JSON)
    _make_session = sessionmaker(bind=_engine, expire_on_commit=False)


def engine() -> Engine:
    if _engine is None:
        raise RuntimeError("The database is not connected yet (connect() was not called)")
    return _engine


def db() -> Session:
    """The database session of the current request (made the first time it's needed)."""
    if "db_session" not in g:
        if _make_session is None:
            raise RuntimeError("The database is not connected yet (connect() was not called)")
        g.db_session = _make_session()
    return g.db_session


def close_session(_error=None) -> None:
    """Runs after every request: close the session (anything not committed is cancelled)."""
    session = g.pop("db_session", None)
    if session is not None:
        session.close()


# Dates: the database stores a month as its first day (2026-10-01), the API uses "2026-10".

def ym(d: date | None) -> str | None:
    """date(2026, 10, 1) -> "2026-10" """
    return d.strftime("%Y-%m") if d else None


def month_date(month: str) -> date:
    """"2026-10" -> date(2026, 10, 1)"""
    year, mon = month.split("-")
    return date(int(year), int(mon), 1)
