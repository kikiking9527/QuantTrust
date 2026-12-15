from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import database
from app.config import get_settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("QT_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    # Pin the chain adapter so tests never depend on a developer's local .env.
    monkeypatch.setenv("QT_CHAIN_ADAPTER", "mock")
    monkeypatch.setenv("QT_ALLOW_MOCK_CHAIN", "true")
    # Empty out the EVM settings so a local .env cannot leak a live adapter
    # configuration into the test run.
    monkeypatch.setenv("QT_EVM_RPC_URL", "")
    monkeypatch.setenv("QT_EVM_CHAIN_ID", "")
    get_settings.cache_clear()
    database.reset_state()
    with TestClient(create_app()) as test_client:
        yield test_client
    database.reset_state()
    get_settings.cache_clear()
