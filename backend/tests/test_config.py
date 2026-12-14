import pytest
from pydantic import ValidationError

from app.chain import MockChainAdapter, chain_mode, get_chain_adapter
from app.chain.errors import ChainConfigError
from app.config import Settings


@pytest.mark.parametrize(
    "value", ["ethereum", "live", "Mock", " mock", "mock ", "", "me-network"]
)
def test_unknown_chain_adapter_is_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        Settings(chain_adapter=value)


def test_mock_adapter_reports_mock() -> None:
    assert chain_mode(Settings(chain_adapter="mock")) == "mock"


def test_me_network_without_config_reports_disabled() -> None:
    # Missing EVM config → fail closed as "disabled", never "live".
    assert chain_mode(Settings(chain_adapter="me_network")) == "disabled"


def test_mock_adapter_disabled_by_config_reports_disabled() -> None:
    settings = Settings(chain_adapter="mock", allow_mock_chain=False)
    assert chain_mode(settings) == "disabled"


def test_chain_mode_only_returns_known_modes() -> None:
    assert chain_mode(Settings(chain_adapter="mock")) in {"mock", "disabled", "live"}
    assert chain_mode(Settings(chain_adapter="me_network")) in {"mock", "disabled", "live"}


def test_get_chain_adapter_returns_mock() -> None:
    adapter = get_chain_adapter(Settings(chain_adapter="mock"))
    assert isinstance(adapter, MockChainAdapter)
    assert adapter.is_mock is True


def test_get_chain_adapter_me_network_requires_config() -> None:
    with pytest.raises(ChainConfigError):
        get_chain_adapter(Settings(chain_adapter="me_network"))


def test_get_chain_adapter_rejects_disabled_mock() -> None:
    settings = Settings(chain_adapter="mock", allow_mock_chain=False)
    with pytest.raises(RuntimeError):
        get_chain_adapter(settings)


@pytest.mark.parametrize(
    "value",
    ["", "   ", " demo-owner", "demo-owner ", " demo-owner ", "x" * 129],
)
def test_invalid_demo_owner_id_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        Settings(demo_owner_id=value)


def test_demo_owner_id_valid() -> None:
    assert Settings(demo_owner_id="demo-owner").demo_owner_id == "demo-owner"


def test_demo_owner_id_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("QT_DEMO_OWNER_ID", raising=False)
    assert Settings().demo_owner_id == "demo-owner"
