"""Database engine and session helpers."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from loglens.config import get_settings


@lru_cache
def get_engine() -> Engine:
    # Created lazily (not at import time) so tests and tools can set
    # DATABASE_URL before the first connection is made.
    # pool_pre_ping discards connections the server closed, e.g. after a
    # database restart, instead of failing the next request.
    return create_engine(get_settings().database_url, pool_pre_ping=True)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
