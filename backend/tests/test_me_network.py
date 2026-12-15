"""Tests for the read-only MEChainAdapter skeleton (offline, stub provider)."""

import pytest

from app.chain.errors import (
    ChainConfigError,
    ChainReadNotImplemented,
    ChainRpcError,
    ChainWriteNotImplemented,
    ContractNotFoundError,
    WrongChainError,
)
from app.chain.me_network import MEChainAdapter
from app.config import Settings


class _StubEth:
    def __init__(self, chain_id: int, code: str = "0x", fail: bool = False) -> None:
        self._chain_id = chain_id
        self._code = code
        self._fail = fail

    @property
    def chain_id(self) -> int:
        return self._chain_id

    def get_code(self, address: str) -> str:
        if self._fail:
            raise ConnectionError("connection failed")
        return self._code


class _StubW3:
    def __init__(self, chain_id: int, code: str = "0x", fail: bool = False) -> None:
        self.eth = _StubEth(chain_id, code, fail)


def _adapter(
    chain_id: int = 400, code: str = "0x", contract: str | None = None
) -> MEChainAdapter:
    return MEChainAdapter(_StubW3(chain_id, code), 400, contract)


def test_get_chain_id_reads_from_provider() -> None:
    assert _adapter().get_chain_id() == 400


def test_is_mock_is_false() -> None:
    assert _adapter().is_mock is False


def test_validate_passes_when_chain_and_contract_match() -> None:
    _adapter(chain_id=400, code="0x60006000", contract="0xabc").validate()


def test_validate_raises_on_wrong_chain_id() -> None:
    with pytest.raises(WrongChainError):
        _adapter(chain_id=2404).validate()


def test_validate_raises_when_contract_missing() -> None:
    with pytest.raises(ContractNotFoundError):
        _adapter(chain_id=400, code="0x", contract="0xabc").validate()


def test_validate_skips_contract_check_when_no_address() -> None:
    _adapter(chain_id=400, code="0x", contract=None).validate()


def test_rpc_failure_is_wrapped_as_typed_error() -> None:
    adapter = MEChainAdapter(_StubW3(400, fail=True), 400, "0xabc")
    with pytest.raises(ChainRpcError):
        adapter.get_code("0xabc")
    with pytest.raises(ChainRpcError):
        adapter.validate()


def test_write_path_raises_not_implemented() -> None:
    adapter = _adapter()
    with pytest.raises(ChainWriteNotImplemented):
        adapter.anchor_audit("audit-1", "agent-1", "deadbeef", 123)
    with pytest.raises(ChainWriteNotImplemented):
        adapter.anchor_agent("agent-1", "hash")
    with pytest.raises(ChainWriteNotImplemented):
        adapter.grant_permission("p", "a", "h1", "h2", 0)
    with pytest.raises(ChainWriteNotImplemented):
        adapter.revoke_permission("p")


def test_read_audit_raises_read_not_implemented() -> None:
    with pytest.raises(ChainReadNotImplemented):
        _adapter().read_audit("audit-1")


def test_from_settings_requires_rpc_url_and_chain_id() -> None:
    with pytest.raises(ChainConfigError):
        MEChainAdapter.from_settings(Settings(chain_adapter="me_network"))
    with pytest.raises(ChainConfigError):
        MEChainAdapter.from_settings(
            Settings(chain_adapter="me_network", evm_rpc_url="http://x", evm_chain_id=None)
        )


def test_chain_mode_reports_live_for_me_network(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.chain import chain_mode
    from app.chain import me_network as mn

    def fake_from_settings(cls, settings):  # noqa: ANN001
        return mn.MEChainAdapter(_StubW3(400), 400)

    monkeypatch.setattr(mn.MEChainAdapter, "from_settings", classmethod(fake_from_settings))
    settings = Settings(
        chain_adapter="me_network", evm_rpc_url="http://x", evm_chain_id=400
    )
    assert chain_mode(settings) == "live"
