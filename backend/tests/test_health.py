from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import database
from app.config import get_settings
from app.main import create_app


def test_health_reports_mock_chain(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["chain_adapter"] == "mock"
    assert body["chain_mode"] == "mock"
    assert body["chain_write_available"] is True


def test_api_status_reports_service(client: TestClient) -> None:
    response = client.get("/api/status")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "QuantTrust"
    assert body["api_version"] == "0.1"
    assert body["chain_mode"] == "mock"
    assert body["chain_write_available"] is True


def test_disabled_chain_endpoints_report_disabled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("QT_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("QT_CHAIN_ADAPTER", "me_network")
    monkeypatch.setenv("QT_EVM_RPC_URL", "")
    monkeypatch.setenv("QT_EVM_CHAIN_ID", "")
    get_settings.cache_clear()
    database.reset_state()
    try:
        with TestClient(create_app()) as client:
            health = client.get("/health")
            assert health.status_code == 200
            assert health.json()["chain_mode"] == "disabled"
            assert health.json()["chain_write_available"] is False

            status = client.get("/api/status")
            assert status.status_code == 200
            assert status.json()["chain_mode"] == "disabled"
            assert status.json()["chain_write_available"] is False
    finally:
        database.reset_state()
        get_settings.cache_clear()
