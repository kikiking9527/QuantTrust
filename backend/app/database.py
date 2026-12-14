from collections.abc import Generator

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings, get_settings
from .db import Base, Permission

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine(settings: Settings) -> Engine:
    global _engine
    if _engine is None:
        connect_args = {}
        if settings.database_url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
        _engine = create_engine(settings.database_url, connect_args=connect_args)
    return _engine


def init_db(settings: Settings) -> None:
    global _session_factory
    engine = get_engine(settings)
    Base.metadata.create_all(engine)
    # ``create_all`` only builds indexes for brand-new tables; a pre-existing
    # SQLite file would silently lack newer indexes (e.g. the active-scope
    # unique guard). Backfill them explicitly. ``checkfirst=True`` skips
    # indexes that already exist; if creation fails (for example because an
    # old DB already contains duplicate active rows), the error propagates
    # rather than being swallowed.
    for index in Permission.__table__.indexes:
        index.create(engine, checkfirst=True)
    _session_factory = sessionmaker(bind=engine, expire_on_commit=False)


def get_session(settings: Settings = Depends(get_settings)) -> Generator[Session, None, None]:
    global _session_factory
    if _session_factory is None:
        init_db(settings)
    assert _session_factory is not None
    with _session_factory() as session:
        yield session


def reset_state() -> None:
    """Dispose of the cached engine/session factory (used by tests)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
