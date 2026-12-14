import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import Session

from app import database
from app.chain.base import AnchorReceipt
from app.config import Settings, get_settings
from app.db import AuditEvent, Report
from app.schemas import AgentCreate, TaskRequest
from app.services import ForbiddenError
from app.services.audit import AuditService
from app.services.executor import AgentExecutor
from app.services.identity import IdentityService
from app.services.permissions import PermissionService

FIXED_NOW = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

_identity = IdentityService()


class _RaisingAdapter:
    name = "mock"
    is_mock = True

    def anchor_audit(self, *args, **kwargs):  # noqa: ANN002, ANN003
        raise RuntimeError("boom")


class _FakeNonMockAdapter:
    name = "fake"
    is_mock = False

    def anchor_audit(self, *args, **kwargs):  # noqa: ANN002, ANN003
        return AnchorReceipt(
            tx_hash="0xdeadbeef", event_ref="0xevent", status="confirmed", is_mock=False
        )


def _payload(key: str) -> dict:
    return {
        "task": "analyze_public_market_snapshot",
        "symbol": "QQQ",
        "idempotency_key": key,
    }


@pytest.fixture(autouse=True)
def _fixed_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QT_DEMO_OWNER_ID", "test-owner")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def session(client: TestClient) -> Session:
    settings = get_settings()
    database.init_db(settings)
    factory = database._session_factory
    assert factory is not None
    with factory() as session:
        yield session


def _create_agent(client: TestClient) -> str:
    return client.post("/api/agents", json={"name": "demo"}).json()["id"]


def _grant_full(client: TestClient, agent_id: str) -> None:
    client.post(
        f"/api/agents/{agent_id}/permissions",
        json={"action": "market:read", "resource": "QQQ"},
    )
    client.post(
        f"/api/agents/{agent_id}/permissions",
        json={"action": "report:create", "resource": "QQQ"},
    )


def _run_task(client: TestClient, agent_id: str, key: str = "k1") -> dict:
    return client.post(f"/api/agents/{agent_id}/tasks", json=_payload(key)).json()


def test_get_audit_success_includes_report(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    audit_id = _run_task(client, agent_id)["audit"]["id"]

    resp = client.get(f"/api/audit/{audit_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["outcome"] == "success"
    assert body["report"]["symbol"] == "QQQ"
    assert body["chain_status"] == "mock"
    assert body["is_mock"] is True


def test_get_audit_denial_has_no_report(client: TestClient) -> None:
    agent_id = _create_agent(client)
    denied = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k"))
    assert denied.status_code == 403
    audit_id = denied.json()["detail"]["audit_id"]

    resp = client.get(f"/api/audit/{audit_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["outcome"] == "denied"
    assert body["report"] is None
    assert body["report_sha256"] == ""


def test_get_audit_missing_returns_404(client: TestClient) -> None:
    resp = client.get(f"/api/audit/{uuid.uuid4()}")
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "audit_not_found"


def test_verify_success_digest_matches(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    audit_id = _run_task(client, agent_id)["audit"]["id"]

    resp = client.post(f"/api/audit/{audit_id}/verify")
    assert resp.status_code == 200
    body = resp.json()
    assert body["digest_match"] is True
    assert body["verified"] is True
    assert body["verification_scope"] == "local_mock_and_offchain"
    assert body["is_mock"] is True
    assert body["has_mock_anchor"] is True
    assert body["stored_digest"] == body["recomputed_digest"]


def test_verify_tampered_report_fails(client: TestClient, session: Session) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    audit_id = _run_task(client, agent_id)["audit"]["id"]

    report_row = session.scalar(select(Report).where(Report.audit_id == audit_id))
    assert report_row is not None
    report_row.canonical_json = report_row.canonical_json.replace('"QQQ"', '"SPY"')
    session.commit()

    resp = client.post(f"/api/audit/{audit_id}/verify")
    assert resp.status_code == 200
    body = resp.json()
    assert body["digest_match"] is False
    assert body["verified"] is False


def test_verify_denial_returns_not_verified(client: TestClient) -> None:
    agent_id = _create_agent(client)
    denied = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k"))
    audit_id = denied.json()["detail"]["audit_id"]

    resp = client.post(f"/api/audit/{audit_id}/verify")
    assert resp.status_code == 200
    body = resp.json()
    assert body["verified"] is False
    assert body["digest_match"] is False
    assert body["message"] is not None


def test_verify_missing_returns_404(client: TestClient) -> None:
    resp = client.post(f"/api/audit/{uuid.uuid4()}/verify")
    assert resp.status_code == 404


def test_audit_isolated_by_owner(client: TestClient, session: Session) -> None:
    other = _identity.register(session, "other-owner", AgentCreate(name="theirs"))
    session.add(
        AuditEvent(
            agent_id=other.id,
            permission_id=None,
            action="a",
            resource="r",
            outcome="success",
            reason=None,
            report_storage_ref=None,
            report_sha256="0" * 64,
            chain_status="offchain",
        )
    )
    session.commit()

    event = session.scalar(select(AuditEvent).where(AuditEvent.agent_id == other.id))
    assert event is not None
    resp = client.get(f"/api/audit/{event.id}")
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "audit_not_found"


def test_init_db_backfills_audit_columns_on_old_db(tmp_path) -> None:
    database.reset_state()
    try:
        db_path = tmp_path / "old.db"
        engine = create_engine(f"sqlite:///{db_path}")
        # Simulate a pre-Phase-3 audit_events table (no idempotency_key /
        # authorization_json columns, no indexes).
        with engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE TABLE audit_events ("
                    "id VARCHAR(36) NOT NULL PRIMARY KEY, "
                    "agent_id VARCHAR(36) NOT NULL, "
                    "permission_id VARCHAR(36), "
                    "action VARCHAR(100) NOT NULL, "
                    "resource VARCHAR(200) NOT NULL, "
                    "outcome VARCHAR(16) NOT NULL, "
                    "reason VARCHAR(200), "
                    "report_storage_ref VARCHAR(200), "
                    "report_sha256 VARCHAR(64) NOT NULL, "
                    "created_at DATETIME NOT NULL, "
                    "chain_tx_hash VARCHAR(66), "
                    "chain_event_ref VARCHAR(66), "
                    "chain_status VARCHAR(16) NOT NULL)"
                )
            )
        engine.dispose()

        database.init_db(Settings(database_url=f"sqlite:///{db_path}"))

        columns = {c["name"] for c in inspect(engine).get_columns("audit_events")}
        assert "idempotency_key" in columns
        assert "authorization_json" in columns
        index_names = {
            index["name"] for index in inspect(engine).get_indexes("audit_events")
        }
        assert "uq_audit_events_idempotency" in index_names
        engine.dispose()
    finally:
        database.reset_state()


def _setup_authorized_agent(session: Session):
    agent = _identity.register(session, "test-owner", AgentCreate(name="demo"))
    perms = PermissionService(_identity)
    perms.grant(session, agent.id, "test-owner", "market:read", "QQQ", None, FIXED_NOW)
    perms.grant(session, agent.id, "test-owner", "report:create", "QQQ", None, FIXED_NOW)
    return agent


def _task_request(key: str = "k") -> TaskRequest:
    return TaskRequest(
        task="analyze_public_market_snapshot", symbol="QQQ", idempotency_key=key
    )


def test_anchor_failure_marks_failed_and_keeps_report(session: Session) -> None:
    agent = _setup_authorized_agent(session)
    audit = AuditService(adapter_factory=lambda s: _RaisingAdapter())
    executor = AgentExecutor(PermissionService(_identity), audit, _identity)

    execution = executor.execute_task(session, agent.id, "test-owner", _task_request(), FIXED_NOW)

    assert execution.chain_status == "failed"
    assert execution.audit.chain_status == "failed"
    assert execution.audit.chain_tx_hash is None

    result = audit.verify(session, execution.audit.id, "test-owner")
    assert result["digest_match"] is True  # report intact
    assert result["verified"] is False  # but no mock anchor
    assert result["has_mock_anchor"] is False
    assert result["message"] is not None


def test_non_mock_receipt_is_not_accepted(session: Session) -> None:
    agent = _setup_authorized_agent(session)
    audit = AuditService(adapter_factory=lambda s: _FakeNonMockAdapter())
    executor = AgentExecutor(PermissionService(_identity), audit, _identity)

    execution = executor.execute_task(session, agent.id, "test-owner", _task_request(), FIXED_NOW)

    assert execution.chain_status == "failed"
    assert execution.audit.chain_tx_hash is None


def test_verify_tampered_digest_fails(client: TestClient, session: Session) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    audit_id = _run_task(client, agent_id)["audit"]["id"]

    event = session.get(AuditEvent, audit_id)
    assert event is not None
    event.report_sha256 = "0" * 64
    session.commit()

    resp = client.post(f"/api/audit/{audit_id}/verify")
    assert resp.status_code == 200
    assert resp.json()["digest_match"] is False
    assert resp.json()["verified"] is False


def test_verify_isolated_by_owner(client: TestClient, session: Session) -> None:
    other = _identity.register(session, "other-owner", AgentCreate(name="theirs"))
    session.add(
        AuditEvent(
            agent_id=other.id,
            permission_id=None,
            action="a",
            resource="r",
            outcome="success",
            reason=None,
            report_storage_ref=None,
            report_sha256="0" * 64,
            chain_status="offchain",
        )
    )
    session.commit()
    event = session.scalar(select(AuditEvent).where(AuditEvent.agent_id == other.id))
    assert event is not None
    resp = client.post(f"/api/audit/{event.id}/verify")
    assert resp.status_code == 404


def test_task_denied_when_permission_expired(session: Session) -> None:
    agent = _identity.register(session, "test-owner", AgentCreate(name="demo"))
    perms = PermissionService(_identity)
    expiry = FIXED_NOW + timedelta(hours=1)
    perms.grant(session, agent.id, "test-owner", "market:read", "QQQ", expiry, FIXED_NOW)
    perms.grant(session, agent.id, "test-owner", "report:create", "QQQ", expiry, FIXED_NOW)

    executor = AgentExecutor(perms, AuditService(), _identity)
    with pytest.raises(ForbiddenError) as exc:
        executor.execute_task(
            session, agent.id, "test-owner", _task_request(), FIXED_NOW + timedelta(hours=2)
        )
    assert exc.value.extra["reason"] == "permission_expired"
    assert exc.value.extra["missing_permissions"]
