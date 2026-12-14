from collections.abc import Generator

from fastapi import Depends
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings, get_settings
from .db import AuditEvent, Base, Permission

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def _enable_sqlite_foreign_keys(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def _set_pragma(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def get_engine(settings: Settings) -> Engine:
    global _engine
    if _engine is None:
        connect_args = {}
        if settings.database_url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
        _engine = create_engine(settings.database_url, connect_args=connect_args)
        if settings.database_url.startswith("sqlite"):
            _enable_sqlite_foreign_keys(_engine)
    return _engine


def _backfill_audit_columns(engine: Engine) -> None:
    """Add columns introduced after the initial schema to a pre-existing table.

    ``create_all`` only builds brand-new tables; it never alters existing ones.
    SQLite has no generic ALTER for arbitrary changes, but adding a nullable
    column is supported. This keeps local databases created before Phase 3
    usable without a manual reset.
    """
    inspector = inspect(engine)
    if "audit_events" not in inspector.get_table_names():
        return
    existing = {col["name"] for col in inspector.get_columns("audit_events")}
    with engine.begin() as conn:
        if "idempotency_key" not in existing:
            conn.execute(
                text("ALTER TABLE audit_events ADD COLUMN idempotency_key VARCHAR(200)")
            )
        if "authorization_json" not in existing:
            conn.execute(
                text("ALTER TABLE audit_events ADD COLUMN authorization_json JSON")
            )


def init_db(settings: Settings) -> None:
    global _session_factory
    engine = get_engine(settings)
    Base.metadata.create_all(engine)
    _backfill_audit_columns(engine)
    # ``create_all`` only builds indexes for brand-new tables; a pre-existing
    # SQLite file would silently lack newer indexes (e.g. the active-scope
    # unique guard and the idempotency guard). Backfill them explicitly.
    # ``checkfirst=True`` skips indexes that already exist; if creation fails
    # (for example because an old DB already contains duplicate active rows),
    # the error propagates rather than being swallowed.
    for model in (Permission, AuditEvent):
        for index in model.__table__.indexes:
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
