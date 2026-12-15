"""Tests for the MEChainAdapter (offline, stub provider).

The write path's happy path needs a real EVM and lives in
``test_chain_anvil.py``; here we cover the read path, configuration gating and
the deny-by-default write guard.
"""

import pytest

from app.chain.errors import (
    ChainConfigError,
    ChainRpcError,
    ChainWriteDisabled,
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

    @staticmethod
    def to_checksum_address(address: str) -> str:
        # The stub does not implement EIP-55; echo the address unchanged.
        return address


_ADDR = "0x" + "11" * 20


def _adapter(
    chain_id: int = 400, code: str = "0x", contract: str | None = None
) -> MEChainAdapter:
    return MEChainAdapter(_StubW3(chain_id, code), 400, contract)


def test_get_chain_id_reads_from_provider() -> None:
    assert _adapter().get_chain_id() == 400


def test_is_mock_is_false() -> None:
    assert _adapter().is_mock is False


def test_validate_passes_when_chain_and_contract_match() -> None:
    _adapter(chain_id=400, code="0x60006000", contract=_ADDR).validate()


def test_validate_raises_on_wrong_chain_id() -> None:
    with pytest.raises(WrongChainError):
        _adapter(chain_id=2404).validate()


def test_validate_raises_when_contract_missing() -> None:
    with pytest.raises(ContractNotFoundError):
        _adapter(chain_id=400, code="0x", contract=_ADDR).validate()


def test_validate_skips_contract_check_when_no_address() -> None:
    _adapter(chain_id=400, code="0x", contract=None).validate()


def test_rpc_failure_is_wrapped_as_typed_error() -> None:
    adapter = MEChainAdapter(_StubW3(400, fail=True), 400, _ADDR)
    with pytest.raises(ChainRpcError):
        adapter.get_code(_ADDR)
    with pytest.raises(ChainRpcError):
        adapter.validate()


def test_write_is_denied_by_default() -> None:
    """No opt-in, no key, no contract => nothing is ever sent."""
    adapter = _adapter()
    assert adapter.chain_write_available is False
    with pytest.raises(ChainWriteDisabled):
        adapter.anchor_audit("audit-1", "agent-1", "00" * 32, 123)


def test_write_stays_disabled_with_key_but_no_opt_in() -> None:
    """A key alone must not enable broadcasting."""
    adapter = MEChainAdapter(
        _StubW3(400, code="0x6000"),
        400,
        _ADDR,
        private_key=_TEST_KEY,
        allow_write=False,
    )
    assert adapter.chain_write_available is False
    with pytest.raises(ChainWriteDisabled):
        adapter.anchor_audit("audit-1", "agent-1", "00" * 32, 123)


def test_write_available_requires_contract_key_and_opt_in() -> None:
    full = MEChainAdapter(
        _StubW3(400, code="0x6000"), 400, _ADDR, private_key=_TEST_KEY, allow_write=True
    )
    assert full.chain_write_available is True
    no_contract = MEChainAdapter(
        _StubW3(400, code="0x6000"), 400, None, private_key=_TEST_KEY, allow_write=True
    )
    assert no_contract.chain_write_available is False


def test_identity_and_permission_writes_stay_offchain() -> None:
    adapter = MEChainAdapter(
        _StubW3(400, code="0x6000"), 400, _ADDR, private_key=_TEST_KEY, allow_write=True
    )
    with pytest.raises(ChainWriteNotImplemented):
        adapter.anchor_agent("agent-1", "hash")
    with pytest.raises(ChainWriteNotImplemented):
        adapter.grant_permission("p", "a", "h1", "h2", 0)
    with pytest.raises(ChainWriteNotImplemented):
        adapter.revoke_permission("p")


def test_read_audit_requires_a_contract_address() -> None:
    with pytest.raises(ChainConfigError):
        _adapter().read_audit("audit-1")


_TEST_KEY = "0x" + "11" * 32


def test_invalid_contract_address_is_a_config_error() -> None:
    with pytest.raises(ChainConfigError):
        MEChainAdapter(_StubW3(400), 400, "0xabc")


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
