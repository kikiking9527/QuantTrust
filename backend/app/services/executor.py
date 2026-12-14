"""Task executor: authorize against required scopes, run the demo agent, and
record audit events.

Authorization is server-authoritative: every required ``(action, resource)``
scope must be independently authorized before the demo agent runs. Denials are
recorded as audit events and surfaced with a structured reason.
"""

import json
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import AuditEvent, Report
from ..demo_agent import analyze_public_market_snapshot
from ..schemas import TaskRequest
from . import ConflictError, ForbiddenError, UnprocessableError, as_utc
from .audit import AuditService
from .identity import IdentityService
from .permissions import PermissionService

# task -> symbol -> required (action, resource) scopes. ALL must be authorized.
_TASK_SCOPES: dict[str, dict[str, list[tuple[str, str]]]] = {
    "analyze_public_market_snapshot": {
        "QQQ": [
            ("market:read", "QQQ"),
            ("report:create", "QQQ"),
        ],
    },
}


@dataclass
class TaskExecution:
    report: dict
    audit: AuditEvent
    chain_status: str
    is_mock: bool
    replayed: bool


class AgentExecutor:
    def __init__(
        self,
        permissions: PermissionService,
        audit: AuditService,
        identity: IdentityService,
    ) -> None:
        self._permissions = permissions
        self._audit = audit
        self._identity = identity

    def execute_task(
        self,
        session: Session,
        agent_id: str,
        owner_id: str,
        request: TaskRequest,
        now: datetime,
    ) -> TaskExecution:
        now = as_utc(now)
        agent = self._identity.get(session, agent_id, owner_id)

        # Idempotency: one audit event per (agent, idempotency_key).
        existing = session.scalar(
            select(AuditEvent).where(
                AuditEvent.agent_id == agent_id,
                AuditEvent.idempotency_key == request.idempotency_key,
            )
        )
        if existing is not None:
            return self._replay(session, existing, request)

        scopes = self._required_scopes(request)
        decisions: list[dict] = []
        for action, resource in scopes:
            decision = self._permissions.evaluate(
                session, agent_id, owner_id, action, resource, now
            )
            decisions.append(
                {
                    "action": action,
                    "resource": resource,
                    "allowed": decision["allowed"],
                    "reason": decision["reason"],
                    "permission_id": decision["permission_id"],
                }
            )
            if not decision["allowed"]:
                denial = self._audit.record_denial(
                    session,
                    agent,
                    request.task,
                    request.symbol,
                    decisions,
                    decision["reason"],
                    request.idempotency_key,
                    now,
                )
                raise ForbiddenError(
                    "permission_denied",
                    "Required permission is missing.",
                    reason=decision["reason"],
                    audit_id=denial.id,
                    missing_permissions=[
                        {"action": d["action"], "resource": d["resource"], "reason": d["reason"]}
                        for d in decisions
                        if not d["allowed"]
                    ],
                )

        report = analyze_public_market_snapshot(request.symbol)
        event = self._audit.create_success_event(
            session,
            agent,
            request.task,
            request.symbol,
            report,
            decisions,
            request.idempotency_key,
            now,
        )
        return TaskExecution(
            report=report,
            audit=event,
            chain_status=event.chain_status,
            is_mock=event.chain_status == "mock",
            replayed=False,
        )

    def _required_scopes(self, request: TaskRequest) -> list[tuple[str, str]]:
        scopes = _TASK_SCOPES.get(request.task, {}).get(request.symbol)
        if scopes is None:
            raise UnprocessableError(
                "unsupported_task",
                f"Unsupported task '{request.task}' for symbol '{request.symbol}'.",
            )
        return scopes

    def _replay(
        self, session: Session, event: AuditEvent, request: TaskRequest
    ) -> TaskExecution:
        if event.action != request.task or event.resource != request.symbol:
            raise ConflictError(
                "idempotency_key_conflict",
                "idempotency_key was already used for a different request.",
            )
        if event.outcome == "denied":
            raise ForbiddenError(
                "permission_denied",
                "Required permission is missing.",
                reason=event.reason or "denied",
                audit_id=event.id,
            )
        report: dict = {}
        report_row = session.scalar(select(Report).where(Report.audit_id == event.id))
        if report_row is not None:
            report = json.loads(report_row.canonical_json)
        return TaskExecution(
            report=report,
            audit=event,
            chain_status=event.chain_status,
            is_mock=event.chain_status == "mock",
            replayed=True,
        )
