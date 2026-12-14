import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import database
from app.config import Settings, get_settings
from app.db import Permission
from app.schemas import AgentCreate
from app.services import NotFoundError, UnprocessableError
from app.services.identity import IdentityService
from app.services.permissions import PermissionService

FIXED_NOW = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

_identity = IdentityService()
_permissions = PermissionService(_identity)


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


def _agent(session: Session, name: str = "atlas"):
    return _identity.register(session, "test-owner", AgentCreate(name=name))


def test_grant_success(client: TestClient) -> None:
    agent_id = client.post("/api/agents", json={"name": "atlas"}).json()["id"]
    resp = client.post(
        f"/api/agents/{agent_id}/permissions",
        json={"action": "read", "resource": "doc:1"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["agent_id"] == agent_id
    assert body["owner_id"] == "test-owner"
    assert body["action"] == "read"
    assert body["resource"] == "doc:1"
    assert body["expires_at"] is None
    assert body["revoked_at"] is None
    assert body["chain_permission_ref"] is None
    assert body["chain_tx_hash"] is None
    assert body["chain_mode"] == "mock"


def test_duplicate_active_grant_is_conflict(client: TestClient) -> None:
    agent_id = client.post("/api/agents", json={"name": "atlas"}).json()["id"]
    payload = {"action": "read", "resource": "doc:1"}
    client.post(f"/api/agents/{agent_id}/permissions", json=payload)
    resp = client.post(f"/api/agents/{agent_id}/permissions", json=payload)
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "duplicate_permission"


def test_revoke_sets_revoked_at_and_is_idempotent(client: TestClient) -> None:
    agent_id = client.post("/api/agents", json={"name": "atlas"}).json()["id"]
    perm_id = (
        client.post(
            f"/api/agents/{agent_id}/permissions",
            json={"action": "read", "resource": "doc:1"},
        ).json()["id"]
    )
    first = client.delete(f"/api/permissions/{perm_id}")
    assert first.status_code == 200
    assert first.json()["revoked_at"] is not None

    second = client.delete(f"/api/permissions/{perm_id}")
    assert second.status_code == 200
    assert second.json()["revoked_at"] == first.json()["revoked_at"]


def test_list_permissions_includes_history(client: TestClient) -> None:
    agent_id = client.post("/api/agents", json={"name": "atlas"}).json()["id"]
    perm_id = (
        client.post(
            f"/api/agents/{agent_id}/permissions",
            json={"action": "read", "resource": "doc:1"},
        ).json()["id"]
    )
    client.delete(f"/api/permissions/{perm_id}")
    resp = client.get(f"/api/agents/{agent_id}/permissions")
    assert resp.status_code == 200
    perms = resp.json()
    assert len(perms) == 1
    assert perms[0]["revoked_at"] is not None


def test_grant_to_missing_agent_is_404(client: TestClient) -> None:
    resp = client.post(
        f"/api/agents/{uuid.uuid4()}/permissions",
        json={"action": "read", "resource": "doc:1"},
    )
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "agent_not_found"


def test_grant_to_disabled_agent_is_409(client: TestClient) -> None:
    agent_id = client.post("/api/agents", json={"name": "atlas"}).json()["id"]
    client.post(f"/api/agents/{agent_id}/disable")
    resp = client.post(
        f"/api/agents/{agent_id}/permissions",
        json={"action": "read", "resource": "doc:1"},
    )
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "agent_inactive"


def test_grant_with_past_expiry_is_422(client: TestClient) -> None:
    agent_id = client.post("/api/agents", json={"name": "atlas"}).json()["id"]
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    resp = client.post(
        f"/api/agents/{agent_id}/permissions",
        json={"action": "read", "resource": "doc:1", "expires_at": past},
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["code"] == "invalid_expires_at"


def test_grant_naive_expiry_is_422(client: TestClient) -> None:
    agent_id = client.post("/api/agents", json={"name": "atlas"}).json()["id"]
    # A *future* naive value: if the timezone validator were missing, this would
    # pass (it is in the future), so only the timezone check can reject it.
    future_naive = "2999-01-01T00:00:00"
    resp = client.post(
        f"/api/agents/{agent_id}/permissions",
        json={"action": "read", "resource": "doc:1", "expires_at": future_naive},
    )
    assert resp.status_code == 422
    # Pydantic validation error (a list), not the domain error body.
    assert isinstance(resp.json()["detail"], list)


@pytest.mark.parametrize(
    "payload",
    [
        {"action": "   ", "resource": "doc:1"},
        {"action": "read", "resource": "   "},
        {"action": "a" * 101, "resource": "doc:1"},
        {"action": "read", "resource": "r" * 201},
    ],
)
def test_grant_blank_or_oversized_scope_is_422(
    client: TestClient, payload: dict
) -> None:
    agent_id = client.post("/api/agents", json={"name": "atlas"}).json()["id"]
    resp = client.post(f"/api/agents/{agent_id}/permissions", json=payload)
    assert resp.status_code == 422


def test_grant_non_owner_rejected(session: Session) -> None:
    agent = _agent(session)
    with pytest.raises(NotFoundError):
        _permissions.grant(session, agent.id, "other-owner", "read", "doc:1", None, FIXED_NOW)


def test_revoke_non_owner_rejected(session: Session) -> None:
    agent = _agent(session)
    perm = _permissions.grant(session, agent.id, "test-owner", "read", "doc:1", None, FIXED_NOW)
    with pytest.raises(NotFoundError):
        _permissions.revoke(session, perm.id, "other-owner", FIXED_NOW)


def test_grant_past_expiry_raises(session: Session) -> None:
    agent = _agent(session)
    with pytest.raises(UnprocessableError):
        _permissions.grant(
            session, agent.id, "test-owner", "read", "doc:1",
            FIXED_NOW - timedelta(seconds=1), FIXED_NOW,
        )


def test_evaluate_agent_not_found(session: Session) -> None:
    result = _permissions.evaluate(session, str(uuid.uuid4()), "test-owner", "read", "doc:1", FIXED_NOW)
    assert result == {"allowed": False, "permission_id": None, "reason": "agent_not_found"}


def test_evaluate_owner_mismatch_reports_agent_not_found(session: Session) -> None:
    agent = _agent(session)
    # A foreign owner and a missing agent must produce the same reason so the
    # API cannot be used to probe for existence.
    foreign = _permissions.evaluate(session, agent.id, "other-owner", "read", "doc:1", FIXED_NOW)
    missing = _permissions.evaluate(session, str(uuid.uuid4()), "test-owner", "read", "doc:1", FIXED_NOW)
    expected = {"allowed": False, "permission_id": None, "reason": "agent_not_found"}
    assert foreign == expected
    assert missing == expected


def test_evaluate_agent_inactive(session: Session) -> None:
    agent = _agent(session)
    _identity.disable(session, agent.id, "test-owner", FIXED_NOW)
    result = _permissions.evaluate(session, agent.id, "test-owner", "read", "doc:1", FIXED_NOW)
    assert result == {"allowed": False, "permission_id": None, "reason": "agent_inactive"}


def test_evaluate_permission_missing(session: Session) -> None:
    agent = _agent(session)
    result = _permissions.evaluate(session, agent.id, "test-owner", "read", "doc:1", FIXED_NOW)
    assert result == {"allowed": False, "permission_id": None, "reason": "permission_missing"}


def test_evaluate_scope_mismatch(session: Session) -> None:
    agent = _agent(session)
    _permissions.grant(session, agent.id, "test-owner", "read", "doc:1", None, FIXED_NOW)
    assert _permissions.evaluate(session, agent.id, "test-owner", "write", "doc:1", FIXED_NOW)["reason"] == "scope_mismatch"
    assert _permissions.evaluate(session, agent.id, "test-owner", "read", "doc:2", FIXED_NOW)["reason"] == "scope_mismatch"


def test_evaluate_permission_revoked(session: Session) -> None:
    agent = _agent(session)
    perm = _permissions.grant(session, agent.id, "test-owner", "read", "doc:1", None, FIXED_NOW)
    _permissions.revoke(session, perm.id, "test-owner", FIXED_NOW)
    result = _permissions.evaluate(session, agent.id, "test-owner", "read", "doc:1", FIXED_NOW)
    assert result == {"allowed": False, "permission_id": perm.id, "reason": "permission_revoked"}


def test_evaluate_permission_expired(session: Session) -> None:
    agent = _agent(session)
    perm = _permissions.grant(
        session, agent.id, "test-owner", "read", "doc:1",
        FIXED_NOW + timedelta(hours=1), FIXED_NOW,
    )
    result = _permissions.evaluate(
        session, agent.id, "test-owner", "read", "doc:1", FIXED_NOW + timedelta(hours=1)
    )
    assert result == {"allowed": False, "permission_id": perm.id, "reason": "permission_expired"}


def test_evaluate_authorized(session: Session) -> None:
    agent = _agent(session)
    perm = _permissions.grant(session, agent.id, "test-owner", "read", "doc:1", None, FIXED_NOW)
    result = _permissions.evaluate(session, agent.id, "test-owner", "read", "doc:1", FIXED_NOW)
    assert result == {"allowed": True, "permission_id": perm.id, "reason": "authorized"}


def test_grant_expiry_equal_now_raises(session: Session) -> None:
    agent = _agent(session)
    with pytest.raises(UnprocessableError):
        _permissions.grant(
            session, agent.id, "test-owner", "read", "doc:1", FIXED_NOW, FIXED_NOW,
        )


def test_regrant_after_revoke_succeeds(session: Session) -> None:
    agent = _agent(session)
    perm = _permissions.grant(session, agent.id, "test-owner", "read", "doc:1", None, FIXED_NOW)
    _permissions.revoke(session, perm.id, "test-owner", FIXED_NOW)
    perm2 = _permissions.grant(session, agent.id, "test-owner", "read", "doc:1", None, FIXED_NOW)
    assert perm2.id != perm.id


def test_regrant_after_expiry_succeeds(session: Session) -> None:
    agent = _agent(session)
    _permissions.grant(
        session, agent.id, "test-owner", "read", "doc:1",
        FIXED_NOW + timedelta(hours=1), FIXED_NOW,
    )
    perm2 = _permissions.grant(
        session, agent.id, "test-owner", "read", "doc:1",
        None, FIXED_NOW + timedelta(hours=2),
    )
    assert perm2.id


def test_active_scope_unique_constraint(session: Session) -> None:
    agent = _agent(session)
    session.add(
        Permission(agent_id=agent.id, owner_id="test-owner", action="read", resource="doc:1")
    )
    session.commit()
    session.add(
        Permission(agent_id=agent.id, owner_id="test-owner", action="read", resource="doc:1")
    )
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


@pytest.mark.parametrize(
    "extra",
    [
        {"owner_id": "test-owner"},
        {"agent_id": "some-agent"},
        {"revoked_at": "2026-01-01T00:00:00Z"},
        {"chain_tx_hash": "0xdeadbeef"},
    ],
)
def test_grant_rejects_server_controlled_fields(
    client: TestClient, extra: dict
) -> None:
    agent_id = client.post("/api/agents", json={"name": "atlas"}).json()["id"]
    resp = client.post(
        f"/api/agents/{agent_id}/permissions",
        json={"action": "read", "resource": "doc:1", **extra},
    )
    assert resp.status_code == 422


def test_http_404_no_existence_leak(client: TestClient, session: Session) -> None:
    other = _identity.register(session, "other-owner", AgentCreate(name="theirs"))
    missing = str(uuid.uuid4())

    grant_payload = {"action": "read", "resource": "doc:1"}

    missing_disable = client.post(f"/api/agents/{missing}/disable")
    other_disable = client.post(f"/api/agents/{other.id}/disable")
    assert missing_disable.status_code == other_disable.status_code == 404
    assert missing_disable.json() == other_disable.json()

    missing_grant = client.post(f"/api/agents/{missing}/permissions", json=grant_payload)
    other_grant = client.post(f"/api/agents/{other.id}/permissions", json=grant_payload)
    assert missing_grant.status_code == other_grant.status_code == 404
    assert missing_grant.json() == other_grant.json()

    missing_list = client.get(f"/api/agents/{missing}/permissions")
    other_list = client.get(f"/api/agents/{other.id}/permissions")
    assert missing_list.status_code == other_list.status_code == 404
    assert missing_list.json() == other_list.json()


def test_init_db_backfills_partial_index_on_old_db(tmp_path) -> None:
    database.reset_state()
    try:
        db_path = tmp_path / "old.db"
        engine = create_engine(f"sqlite:///{db_path}")
        # Simulate a pre-existing permissions table created before the partial
        # unique index existed (no indexes at all).
        with engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE TABLE permissions ("
                    "id VARCHAR(36) NOT NULL PRIMARY KEY, "
                    "agent_id VARCHAR(36) NOT NULL, "
                    "owner_id VARCHAR(128) NOT NULL, "
                    "action VARCHAR(100) NOT NULL, "
                    "resource VARCHAR(200) NOT NULL, "
                    "expires_at DATETIME, "
                    "revoked_at DATETIME, "
                    "created_at DATETIME NOT NULL, "
                    "chain_permission_ref VARCHAR(66), "
                    "chain_tx_hash VARCHAR(66))"
                )
            )
        engine.dispose()

        database.init_db(Settings(database_url=f"sqlite:///{db_path}"))

        index_names = {
            index["name"] for index in inspect(engine).get_indexes("permissions")
        }
        assert "uq_permissions_active_scope" in index_names
        engine.dispose()
    finally:
        database.reset_state()
