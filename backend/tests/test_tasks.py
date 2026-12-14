import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import database
from app.config import get_settings
from app.db import AuditEvent
from app.schemas import AgentCreate, TaskRequest
from app.services import ConflictError
from app.services.audit import AuditService
from app.services.executor import AgentExecutor
from app.services.identity import IdentityService
from app.services.permissions import PermissionService

FIXED_NOW = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

_identity = IdentityService()
_permissions = PermissionService(_identity)
_audit = AuditService()
_executor = AgentExecutor(_permissions, _audit, _identity)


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


def _grant(client: TestClient, agent_id: str, action: str, resource: str) -> None:
    client.post(
        f"/api/agents/{agent_id}/permissions",
        json={"action": action, "resource": resource},
    )


def _grant_full(client: TestClient, agent_id: str) -> None:
    _grant(client, agent_id, "market:read", "QQQ")
    _grant(client, agent_id, "report:create", "QQQ")


def test_task_success_with_full_permissions(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    resp = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k1"))
    assert resp.status_code == 201
    body = resp.json()
    assert body["report"]["symbol"] == "QQQ"
    assert body["report"]["task"] == "analyze_public_market_snapshot"
    assert body["chain_status"] == "mock"
    assert body["is_mock"] is True
    audit = body["audit"]
    assert audit["outcome"] == "success"
    assert audit["chain_status"] == "mock"
    assert audit["chain_tx_hash"].startswith("MOCK-")
    assert audit["chain_event_ref"].startswith("MOCK-")
    assert len(audit["report_sha256"]) == 64


def test_task_denied_when_one_scope_missing(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant(client, agent_id, "market:read", "QQQ")
    resp = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k"))
    assert resp.status_code == 403
    detail = resp.json()["detail"]
    assert detail["code"] == "permission_denied"
    assert detail["reason"] == "scope_mismatch"
    assert detail["missing_permissions"] == [
        {"action": "report:create", "resource": "QQQ", "reason": "scope_mismatch"}
    ]


def test_task_denied_when_no_permissions(client: TestClient) -> None:
    agent_id = _create_agent(client)
    resp = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k"))
    assert resp.status_code == 403
    assert resp.json()["detail"]["reason"] == "permission_missing"


def test_task_denied_after_revoke(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant(client, agent_id, "market:read", "QQQ")
    report_perm = client.post(
        f"/api/agents/{agent_id}/permissions",
        json={"action": "report:create", "resource": "QQQ"},
    ).json()["id"]
    assert client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k1")).status_code == 201

    client.delete(f"/api/permissions/{report_perm}")
    resp = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k2"))
    assert resp.status_code == 403
    assert resp.json()["detail"]["reason"] == "permission_revoked"


def test_task_denied_for_disabled_agent(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    client.post(f"/api/agents/{agent_id}/disable")
    resp = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k"))
    assert resp.status_code == 403
    assert resp.json()["detail"]["reason"] == "agent_inactive"


def test_task_missing_agent_returns_404(client: TestClient) -> None:
    resp = client.post(f"/api/agents/{uuid.uuid4()}/tasks", json=_payload("k"))
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "agent_not_found"


def test_task_replay_same_key_returns_200_no_duplicate(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    first = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k1"))
    assert first.status_code == 201
    second = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k1"))
    assert second.status_code == 200
    assert second.json()["audit"]["id"] == first.json()["audit"]["id"]


def test_task_is_deterministic(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    a = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k1")).json()
    b = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k2")).json()
    assert a["report"] == b["report"]
    assert a["audit"]["report_sha256"] == b["audit"]["report_sha256"]


def test_task_rejects_unknown_symbol(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    resp = client.post(
        f"/api/agents/{agent_id}/tasks",
        json={"task": "analyze_public_market_snapshot", "symbol": "SPY", "idempotency_key": "k"},
    )
    assert resp.status_code == 422


def test_task_denied_reports_all_missing_scopes(client: TestClient) -> None:
    agent_id = _create_agent(client)  # no permissions granted
    resp = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k"))
    assert resp.status_code == 403
    detail = resp.json()["detail"]
    assert detail["missing_permissions"] == [
        {"action": "market:read", "resource": "QQQ", "reason": "permission_missing"},
        {"action": "report:create", "resource": "QQQ", "reason": "permission_missing"},
    ]


def test_task_rejects_extra_field(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    resp = client.post(
        f"/api/agents/{agent_id}/tasks", json={**_payload("k"), "owner_id": "evil"}
    )
    assert resp.status_code == 422


def test_same_key_different_request_is_conflict(session: Session) -> None:
    agent = _identity.register(session, "test-owner", AgentCreate(name="demo"))
    session.add(
        AuditEvent(
            agent_id=agent.id,
            permission_id=None,
            action="other_task",
            resource="QQQ",
            outcome="success",
            reason=None,
            report_storage_ref=None,
            report_sha256="0" * 64,
            chain_status="offchain",
            idempotency_key="k1",
        )
    )
    session.commit()
    req = TaskRequest(
        task="analyze_public_market_snapshot", symbol="QQQ", idempotency_key="k1"
    )
    with pytest.raises(ConflictError):
        _executor.execute_task(session, agent.id, "test-owner", req, FIXED_NOW)
