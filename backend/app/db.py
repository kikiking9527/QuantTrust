import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    chain_agent_id: Mapped[str | None] = mapped_column(String(66), nullable=True)
    owner_id: Mapped[str] = mapped_column(String(128), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[str] = mapped_column(String(64), default="0.1.0")
    capabilities_json: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    chain_tx_hash: Mapped[str | None] = mapped_column(String(66), nullable=True)


class Permission(Base):
    __tablename__ = "permissions"
    # At most one non-revoked permission per (agent, action, resource). The
    # partial unique index is the authoritative guard against concurrent
    # duplicate grants (the service also checks before insert, but this closes
    # the race).
    __table_args__ = (
        Index(
            "uq_permissions_active_scope",
            "agent_id",
            "action",
            "resource",
            unique=True,
            sqlite_where=text("revoked_at IS NULL"),
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), index=True)
    owner_id: Mapped[str] = mapped_column(String(128), index=True)
    action: Mapped[str] = mapped_column(String(100))
    resource: Mapped[str] = mapped_column(String(200))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    chain_permission_ref: Mapped[str | None] = mapped_column(String(66), nullable=True)
    chain_tx_hash: Mapped[str | None] = mapped_column(String(66), nullable=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    # One audit event per (agent, idempotency_key), used to replay or reject a
    # repeated task request without double-execution or double-anchoring.
    __table_args__ = (
        Index(
            "uq_audit_events_idempotency",
            "agent_id",
            "idempotency_key",
            unique=True,
            sqlite_where=text("idempotency_key IS NOT NULL"),
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), index=True)
    permission_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    action: Mapped[str] = mapped_column(String(100))
    resource: Mapped[str] = mapped_column(String(200))
    outcome: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    report_storage_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)
    report_sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    chain_tx_hash: Mapped[str | None] = mapped_column(String(66), nullable=True)
    chain_event_ref: Mapped[str | None] = mapped_column(String(66), nullable=True)
    chain_status: Mapped[str] = mapped_column(String(16), default="offchain")
    idempotency_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    authorization_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Report(Base):
    """Off-chain storage of the exact canonical JSON for a success audit event."""

    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    audit_id: Mapped[str] = mapped_column(
        ForeignKey("audit_events.id"), unique=True, index=True
    )
    canonical_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
