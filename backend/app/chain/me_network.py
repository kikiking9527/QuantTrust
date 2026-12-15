"""ME Network (Ethermint) EVM adapter — READ-ONLY skeleton.

Connects to an Ethermint EVM JSON-RPC endpoint, validates the chain ID, and can
check contract code presence. It does NOT sign or broadcast any transaction:
the write path is deliberately unimplemented until the ME Network integration
gate (``docs/ME_NETWORK_NOTES.md``) passes.

The sender account model is Ethermint: a ``me1`` Bech32 address is the Ethermint
encoding of the same secp256k1 account as its ``0x`` address. This adapter
speaks the EVM JSON-RPC protocol directly and does not require ME ID binding.
"""

from __future__ import annotations

from typing import Any

from .base import AnchorReceipt, ChainAdapter
from .errors import (
    ChainConfigError,
    ChainReadNotImplemented,
    ChainRpcError,
    ChainWriteNotImplemented,
    ContractNotFoundError,
    WrongChainError,
)


class MEChainAdapter(ChainAdapter):
    name = "me_network"
    is_mock = False

    def __init__(
        self,
        w3: Any,
        expected_chain_id: int,
        contract_address: str | None = None,
    ) -> None:
        # ``w3`` is a web3.Web3-like object exposing ``eth.chain_id`` and
        # ``eth.get_code``. Production injects ``web3.Web3(HTTPProvider(...))``;
        # tests inject a small stub with the same attributes.
        self._w3 = w3
        self._expected_chain_id = expected_chain_id
        self._contract_address = contract_address

    @classmethod
    def from_settings(cls, settings) -> "MEChainAdapter":
        if not settings.evm_rpc_url or settings.evm_chain_id is None:
            raise ChainConfigError(
                "me_network adapter requires QT_EVM_RPC_URL and QT_EVM_CHAIN_ID."
            )
        from web3 import Web3

        w3 = Web3(
            Web3.HTTPProvider(
                settings.evm_rpc_url,
                request_kwargs={"timeout": settings.evm_request_timeout_seconds},
                # Disable web3's default 5x retry so the total wait is bounded by
                # evm_request_timeout_seconds, not ~5x it.
                exception_retry_configuration=None,
            )
        )
        return cls(w3, settings.evm_chain_id, settings.evm_contract_address)

    def get_chain_id(self) -> int:
        """Read-only: the numeric EVM chain ID reported by the endpoint."""
        try:
            return int(self._w3.eth.chain_id)
        except Exception as exc:  # noqa: BLE001 - convert to a typed error
            raise ChainRpcError("eth_chainId") from exc

    def get_code(self, address: str) -> Any:
        """Read-only: runtime bytecode at ``address`` (``0x`` if none)."""
        try:
            return self._w3.eth.get_code(address)
        except Exception as exc:  # noqa: BLE001 - convert to a typed error
            raise ChainRpcError("eth_getCode") from exc

    def validate(self) -> None:
        """Fail closed unless the connected chain and contract match config.

        This is the read-only preflight: it verifies the numeric EVM chain ID
        (never the Hub chain-ID string) and, when a contract address is
        configured, that runtime bytecode exists there.
        """
        observed = self.get_chain_id()
        if observed != self._expected_chain_id:
            raise WrongChainError(self._expected_chain_id, observed)
        if self._contract_address:
            code = self.get_code(self._contract_address)
            if not code or code in ("0x", b"", b"0x"):
                raise ContractNotFoundError(self._contract_address)

    # --- Write path: intentionally unimplemented (read-only skeleton) ---

    def anchor_agent(self, agent_id: str, metadata_hash: str) -> AnchorReceipt:
        raise ChainWriteNotImplemented("anchor_agent")

    def grant_permission(
        self,
        permission_id: str,
        agent_id: str,
        action_hash: str,
        resource_hash: str,
        expires_at: int,
    ) -> AnchorReceipt:
        raise ChainWriteNotImplemented("grant_permission")

    def revoke_permission(self, permission_id: str) -> AnchorReceipt:
        raise ChainWriteNotImplemented("revoke_permission")

    def anchor_audit(
        self, audit_id: str, agent_id: str, output_digest: str, timestamp: int
    ) -> AnchorReceipt:
        raise ChainWriteNotImplemented("anchor_audit")

    def read_audit(self, audit_id: str) -> dict | None:
        raise ChainReadNotImplemented("read_audit")
