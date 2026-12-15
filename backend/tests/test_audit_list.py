"""Tests for the per-agent audit list endpoint used by the dashboard timeline."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings


def _payload(key: str) -> dict:
    return {
        "task": "analyze_public_market_snapshot",
        "symbol": "QQQ",
        "idempotency_key": key,
    }


def _create_agent(client: TestClient) -> str:
    return client.post("/api/agents", json={"name": "demo"}).json()["id"]


def _grant_full(client: TestClient, agent_id: str) -> None:
    for action in ("market:read", "report:create"):
        client.post(
            f"/api/agents/{agent_id}/permissions",
            json={"action": action, "resource": "QQQ"},
        )


def test_lists_success_and_denial_events_newest_first(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    first = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k1"))
    assert first.status_code == 201

    # Revoke one scope so the next attempt is denied (and recorded).
    permissions = client.get(f"/api/agents/{agent_id}/permissions").json()
    report_perm = next(p for p in permissions if p["action"] == "report:create")
    client.delete(f"/api/permissions/{report_perm['id']}")

    denied = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k2"))
    assert denied.status_code == 403

    resp = client.get(f"/api/agents/{agent_id}/audit")
    assert resp.status_code == 200
    events = resp.json()
    assert len(events) == 2
    # Newest first: the denial was recorded after the success.
    assert events[0]["outcome"] == "denied"
    assert events[1]["outcome"] == "success"
    assert events[1]["id"] == first.json()["audit"]["id"]


def test_list_omits_report_bodies_but_keeps_digest(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    created = client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k1")).json()

    event = client.get(f"/api/agents/{agent_id}/audit").json()[0]
    assert event["report"] is None
    assert event["report_sha256"] == created["audit"]["report_sha256"]
    assert len(event["report_sha256"]) == 64

    # The full report remains available through the single-audit endpoint.
    detail = client.get(f"/api/audit/{event['id']}").json()
    assert detail["report"]["symbol"] == "QQQ"


def test_list_shows_chain_status_and_mock_flag(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    client.post(f"/api/agents/{agent_id}/tasks", json=_payload("k1"))

    event = client.get(f"/api/agents/{agent_id}/audit").json()[0]
    assert event["chain_status"] == "mock"
    assert event["is_mock"] is True
    assert event["chain_tx_hash"].startswith("MOCK-")


def test_list_returns_empty_array_for_agent_without_events(client: TestClient) -> None:
    agent_id = _create_agent(client)
    resp = client.get(f"/api/agents/{agent_id}/audit")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_unknown_agent_returns_404(client: TestClient) -> None:
    resp = client.get(f"/api/agents/{uuid.uuid4()}/audit")
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "agent_not_found"


def test_list_rejects_foreign_owner_with_404(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    agent_id = _create_agent(client)

    # Same agent id, different owner: must not leak existence.
    monkeypatch.setenv("QT_DEMO_OWNER_ID", "another-owner")
    get_settings.cache_clear()
    resp = client.get(f"/api/agents/{agent_id}/audit")
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "agent_not_found"


def test_list_respects_limit(client: TestClient) -> None:
    agent_id = _create_agent(client)
    _grant_full(client, agent_id)
    for index in range(3):
        client.post(f"/api/agents/{agent_id}/tasks", json=_payload(f"k{index}"))

    resp = client.get(f"/api/agents/{agent_id}/audit", params={"limit": 2})
    assert resp.status_code == 200
    assert len(resp.json()) == 2

    # Newest-first ordering means the limit keeps the most recent events.
    full = client.get(f"/api/agents/{agent_id}/audit").json()
    assert [event["id"] for event in resp.json()] == [event["id"] for event in full[:2]]


@pytest.mark.parametrize("limit", [0, -1, 201])
def test_list_rejects_out_of_range_limit(client: TestClient, limit: int) -> None:
    agent_id = _create_agent(client)
    resp = client.get(f"/api/agents/{agent_id}/audit", params={"limit": limit})
    assert resp.status_code == 422
