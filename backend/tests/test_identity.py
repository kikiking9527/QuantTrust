import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import database
from app.config import get_settings
from app.main import create_app
from app.schemas import AgentCreate
from app.services.identity import IdentityService

_identity = IdentityService()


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


def test_register_success_uses_server_owner_active_and_mock_chain(client: TestClient) -> None:
    resp = client.post("/api/agents", json={"name": "atlas"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["owner_id"] == "test-owner"
    assert body["name"] == "atlas"
    assert body["status"] == "active"
    assert body["capabilities"] == []
    assert body["chain_agent_id"] is None
    assert body["chain_tx_hash"] is None
    assert body["chain_mode"] == "mock"
    assert body["id"]


def test_duplicate_name_is_conflict(client: TestClient) -> None:
    client.post("/api/agents", json={"name": "atlas"})
    resp = client.post("/api/agents", json={"name": "atlas"})
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "duplicate_agent"


def test_owner_id_in_body_is_rejected(client: TestClient) -> None:
    resp = client.post("/api/agents", json={"name": "atlas", "owner_id": "evil"})
    assert resp.status_code == 422


def test_list_is_isolated_by_owner(client: TestClient, session: Session) -> None:
    client.post("/api/agents", json={"name": "mine"})
    _identity.register(session, "other-owner", AgentCreate(name="theirs"))
    resp = client.get("/api/agents")
    assert resp.status_code == 200
    assert [agent["name"] for agent in resp.json()] == ["mine"]


def test_get_missing_agent_returns_404(client: TestClient) -> None:
    resp = client.get(f"/api/agents/{uuid.uuid4()}")
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "agent_not_found"


def test_disable_success(client: TestClient) -> None:
    agent_id = client.post("/api/agents", json={"name": "atlas"}).json()["id"]
    resp = client.post(f"/api/agents/{agent_id}/disable")
    assert resp.status_code == 200
    assert resp.json()["status"] == "disabled"


def test_disable_is_idempotent(client: TestClient) -> None:
    agent_id = client.post("/api/agents", json={"name": "atlas"}).json()["id"]
    first = client.post(f"/api/agents/{agent_id}/disable")
    second = client.post(f"/api/agents/{agent_id}/disable")
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["status"] == "disabled"


def test_disable_non_owned_agent_is_404(client: TestClient, session: Session) -> None:
    other = _identity.register(session, "other-owner", AgentCreate(name="theirs"))
    resp = client.post(f"/api/agents/{other.id}/disable")
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "agent_not_found"


def test_agent_chain_mode_reports_disabled_when_adapter_me_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("QT_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("QT_CHAIN_ADAPTER", "me_network")
    monkeypatch.setenv("QT_ALLOW_MOCK_CHAIN", "true")
    monkeypatch.setenv("QT_DEMO_OWNER_ID", "test-owner")
    get_settings.cache_clear()
    database.reset_state()
    try:
        with TestClient(create_app()) as client:
            resp = client.post("/api/agents", json={"name": "atlas"})
            assert resp.status_code == 201
            assert resp.json()["chain_mode"] == "disabled"
    finally:
        database.reset_state()
        get_settings.cache_clear()
