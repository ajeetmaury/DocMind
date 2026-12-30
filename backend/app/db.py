"""Synchronous SQLAlchemy engine and request-scoped sessions."""

from collections.abc import Generator
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create the process-wide engine on first database use."""

    database_url = get_settings().database_url
    if not database_url:
        raise RuntimeError("DATABASE_URL must be configured before database use")
    return create_engine(database_url, pool_pre_ping=True)


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return the shared factory for short-lived synchronous sessions."""

    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield one session and turn connection failures into a safe 503 response."""

    try:
        session = get_session_factory()()
    except OperationalError as exc:
        raise HTTPException(
            status_code=503, detail="Database is temporarily unavailable"
        ) from exc

    try:
        yield session
    except OperationalError as exc:
        session.rollback()
        raise HTTPException(
            status_code=503, detail="Database is temporarily unavailable"
        ) from exc
    finally:
        session.close()
