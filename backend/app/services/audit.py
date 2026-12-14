"""Audit service: canonicalize, hash, store off-chain and (mock-)anchor.

Verification is based on the database record (the off-chain report text and the
stored digest), NOT on the mock adapter's in-memory state. A mock anchor is
labelled ``chain_status="mock"`` and never presented as a live chain record.
"""

import hashlib
import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import canonical_json
from ..chain import get_chain_adapter
from ..chain.base import AnchorReceipt
from ..config import get_settings
from ..db import Agent, AuditEvent, Report
from . import NotFoundError, as_utc


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class AuditService:
    """Canonicalize, hash, store and (mock-)anchor audit records."""

    def __init__(self, adapter_factory=get_chain_adapter) -> None:
        self._adapter_factory = adapter_factory

    def _safe_anchor(
        self, audit_id: str, agent_id: str, digest: str, timestamp: int
    ) -> AnchorReceipt | None:
        """Anchor and swallow adapter failures; never fake a live receipt."""
        try:
            adapter = self._adapter_factory(get_settings())
            return adapter.anchor_audit(audit_id, agent_id, digest, timestamp)
        except Exception:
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

        # Mock anchor. Only accept a clearly-labelled mock receipt; otherwise
        # mark failed but keep the off-chain report and audit event.
        receipt = self._safe_anchor(event.id, agent.id, digest, int(now.timestamp()))
        if (
            receipt is not None
            and receipt.is_mock
            and receipt.tx_hash.startswith("MOCK-")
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

    def verify(self, session: Session, audit_id: str, owner_id: str) -> dict:
        event, _report = self.get_audit(session, audit_id, owner_id)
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
                "anchor_match": False,
                "message": "Denial event has no report to verify.",
            }

        report_row = session.scalar(select(Report).where(Report.audit_id == event.id))
        if report_row is None:
            return {
                **base,
                "digest_match": False,
                "verified": False,
                "recomputed_digest": None,
                "anchor_match": False,
                "message": "Report storage not found; cannot verify digest.",
            }

        recomputed = _sha256_text(report_row.canonical_json)
        digest_match = recomputed == stored_digest
        anchor_match = is_mock and (event.chain_tx_hash or "").startswith("MOCK-")
        verified = digest_match and is_mock
        return {
            **base,
            "digest_match": digest_match,
            "verified": verified,
            "recomputed_digest": recomputed,
            "anchor_match": anchor_match,
            "message": None,
        }
