"""Audit service: canonicalize, hash, store off-chain and (mock-)anchor.

Verification is based on the database record (the off-chain report text and the
stored digest), NOT on the mock adapter's in-memory state. A mock anchor is
labelled ``chain_status="mock"`` and never presented as a live chain record.
"""

import hashlib
import json
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import canonical_json
from ..chain import chain_mode, get_chain_adapter
from ..chain.base import AnchorReceipt
from ..config import get_settings
from ..db import Agent, AuditEvent, Report
from . import NotFoundError, as_utc

logger = logging.getLogger(__name__)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class AuditService:
    """Canonicalize, hash, store and (mock-)anchor audit records."""

    def __init__(self, adapter_factory=get_chain_adapter, settings_factory=get_settings) -> None:
        self._adapter_factory = adapter_factory
        self._settings_factory = settings_factory

    def _chain_mode(self) -> str:
        return chain_mode(self._settings_factory())

    def _safe_anchor(
        self, audit_id: str, agent_id: str, digest: str, timestamp: int
    ) -> AnchorReceipt | None:
        """Anchor and swallow adapter failures; never fake a live receipt."""
        try:
            adapter = self._adapter_factory(self._settings_factory())
            return adapter.anchor_audit(audit_id, agent_id, digest, timestamp)
        except Exception as exc:  # noqa: BLE001 - report status, not crash
            logger.warning("Audit anchor failed for %s: %s", audit_id, type(exc).__name__)
            return None

    def create_success_event(
        self,
        session: Session,
        agent: Agent,
        action: str,
        resource: str,
        report: dict,
        decisions: list[dict],
        idempotency_key: str,
        now: datetime,
    ) -> AuditEvent:
        now = as_utc(now)
        canonical = canonical_json(report)
        digest = _sha256_text(canonical.decode("utf-8"))

        event = AuditEvent(
            agent_id=agent.id,
            permission_id=decisions[0].get("permission_id") if decisions else None,
            action=action,
            resource=resource,
            outcome="success",
            reason=None,
            report_storage_ref=None,
            report_sha256=digest,
            chain_status="offchain",
            idempotency_key=idempotency_key,
            authorization_json=decisions,
        )
        session.add(event)
        session.flush()  # populate event.id

        report_row = Report(audit_id=event.id, canonical_json=canonical.decode("utf-8"))
        session.add(report_row)
        session.flush()
        event.report_storage_ref = report_row.id
        session.commit()

        # Anchoring is only meaningful in mock mode. When the chain adapter is
        # not mock (live read-only or disabled), leave the event off-chain
        # rather than labelling a non-attempt as a failure.
        if self._chain_mode() != "mock":
            session.commit()
            session.refresh(event)
            return event

        receipt = self._safe_anchor(event.id, agent.id, digest, int(now.timestamp()))
        if (
            receipt is not None
            and receipt.is_mock
            and receipt.status == "mock"
            and receipt.tx_hash.startswith("MOCK-")
            and receipt.event_ref.startswith("MOCK-")
        ):
            event.chain_tx_hash = receipt.tx_hash
            event.chain_event_ref = receipt.event_ref
            event.chain_status = "mock"
        else:
            event.chain_status = "failed"
        session.commit()
        session.refresh(event)
        return event

    def record_denial(
        self,
        session: Session,
        agent: Agent,
        action: str,
        resource: str,
        decisions: list[dict],
        reason: str,
        idempotency_key: str,
        now: datetime,
    ) -> AuditEvent:
        now = as_utc(now)
        event = AuditEvent(
            agent_id=agent.id,
            permission_id=None,
            action=action,
            resource=resource,
            outcome="denied",
            reason=reason,
            report_storage_ref=None,
            report_sha256="",
            chain_status="offchain",
            idempotency_key=idempotency_key,
            authorization_json=decisions,
        )
        session.add(event)
        session.commit()
        session.refresh(event)
        return event

    def get_audit(
        self, session: Session, audit_id: str, owner_id: str
    ) -> tuple[AuditEvent, dict | None]:
        event = session.get(AuditEvent, audit_id)
        if event is None:
            raise NotFoundError("audit_not_found", "Audit not found.")
        agent = session.get(Agent, event.agent_id)
        if agent is None or agent.owner_id != owner_id:
            raise NotFoundError("audit_not_found", "Audit not found.")

        report: dict | None = None
        if event.outcome == "success":
            report_row = session.scalar(select(Report).where(Report.audit_id == event.id))
            if report_row is not None:
                report = json.loads(report_row.canonical_json)
        return event, report

    def list_for_agent(
        self, session: Session, agent_id: str, owner_id: str, limit: int = 50
    ) -> list[AuditEvent]:
        """Newest-first audit events for one owned agent.

        Returns metadata only: report bodies stay behind ``get_audit`` so a
        timeline never has to ship full reports to the browser.
        """
        agent = session.get(Agent, agent_id)
        # Same 404 for "missing" and "not yours" so ownership is not leaked.
        if agent is None or agent.owner_id != owner_id:
            raise NotFoundError("agent_not_found", "Agent not found.")
        stmt = (
            select(AuditEvent)
            .where(AuditEvent.agent_id == agent.id)
            .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
            .limit(limit)
        )
        return list(session.scalars(stmt))

    def verify(self, session: Session, audit_id: str, owner_id: str) -> dict:
        event, _ = self.get_audit(session, audit_id, owner_id)
        stored_digest = event.report_sha256
        is_mock = event.chain_status == "mock"
        base = {
            "audit_id": event.id,
            "chain_status": event.chain_status,
            "is_mock": is_mock,
            "verification_scope": "local_mock_and_offchain",
            "stored_digest": stored_digest,
        }

        if event.outcome == "denied":
            return {
                **base,
                "digest_match": False,
                "verified": False,
                "recomputed_digest": None,
                "has_mock_anchor": False,
                "message": "Denial event has no report to verify.",
            }

        report_row = session.scalar(select(Report).where(Report.audit_id == event.id))
        if report_row is None:
            return {
                **base,
                "digest_match": False,
                "verified": False,
                "recomputed_digest": None,
                "has_mock_anchor": False,
                "message": "Report storage not found; cannot verify digest.",
            }

        recomputed = _sha256_text(report_row.canonical_json)
        digest_match = recomputed == stored_digest
        has_mock_anchor = is_mock and (event.chain_tx_hash or "").startswith("MOCK-")
        verified = digest_match and has_mock_anchor

        message = None
        if not digest_match:
            message = "Stored report does not match the recorded digest."
        elif not has_mock_anchor:
            message = (
                "Digest matches, but no mock anchor is recorded; this is not an "
                "independent chain verification."
            )

        return {
            **base,
            "digest_match": digest_match,
            "verified": verified,
            "recomputed_digest": recomputed,
            "has_mock_anchor": has_mock_anchor,
            "message": message,
        }
