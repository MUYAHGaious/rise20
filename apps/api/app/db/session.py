"""Database engine and the per-request session dependency."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(str(get_settings().database_url), pool_pre_ping=True, pool_size=10)


def get_db() -> Iterator[Session]:
    """One transaction per request: committed by the route when it succeeds, rolled back otherwise."""
    factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    with factory() as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise
