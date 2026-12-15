"""ME Network (Ethermint) EVM adapter.

Connects to an Ethermint EVM JSON-RPC endpoint, validates the chain ID, reads
the audit-anchor contract, and — only when explicitly enabled — signs and
broadcasts an ``anchorAudit`` transaction.

Safety rules encoded here:

- The chain ID from configuration must match ``eth_chainId`` before anything is
  signed or sent (fail closed on a wrong or unknown chain).
- Writes require a contract address, a signer key **and**
  ``allow_live_chain_write``; otherwise :class:`ChainWriteDisabled` is raised
  and nothing is sent.
- A successful transaction is not treated as a successful anchor. The record is
  read back from the contract (``auditExists`` + ``getAudit``) and compared
  field by field. A mismatch raises :class:`ChainReadbackMismatch`.
- An exact duplicate never sends a transaction: the contract treats it as a
  no-op with first-write-wins, so the adapter reports ``already_anchored``
  instead of burning gas to prove it.
- No exception message contains the RPC URL or the private key.

Identity and permission state stay off-chain by design (see ``ARCHITECTURE.md``);
only the audit commitment is anchored.
"""

from __future__ import annotations

import re
from typing import Any

from .base import AnchorReceipt, ChainAdapter
from .errors import (
    ChainConfigError,
    ChainPayloadError,
    ChainReadbackMismatch,
    ChainReceiptTimeout,
    ChainRpcError,
    ChainTxFailed,
    ChainWriteDisabled,
    ChainWriteNotImplemented,
    ContractNotFoundError,
    WrongChainError,
)

# --- Deterministic key encoding (must match contracts/README.md byte for byte) ---

AUDIT_KEY_PREFIX = "QuantTrust/audit/v1:"
AGENT_KEY_PREFIX = "QuantTrust/agent/v1:"

# Minimal ABI: only what the backend actually calls. Keeping it small means a
# contract change cannot silently change what we send.
AUDIT_ANCHOR_ABI: list[dict[str, Any]] = [
    {
        "type": "function",
        "name": "anchorAudit",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": "auditId", "type": "bytes32"},
            {"name": "agentId", "type": "bytes32"},
            {"name": "outputDigest", "type": "bytes32"},
            {"name": "timestamp", "type": "uint64"},
        ],
        "outputs": [],
    },
    {
        "type": "function",
        "name": "getAudit",
        "stateMutability": "view",
        "inputs": [{"name": "auditId", "type": "bytes32"}],
        "outputs": [
            {"name": "agentId", "type": "bytes32"},
            {"name": "outputDigest", "type": "bytes32"},
            {"name": "timestamp", "type": "uint64"},
        ],
    },
    {
        "type": "function",
        "name": "auditExists",
        "stateMutability": "view",
        "inputs": [{"name": "auditId", "type": "bytes32"}],
        "outputs": [{"name": "", "type": "bool"}],
    },
    {
        "type": "function",
        "name": "writer",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "address"}],
    },
    {
        "type": "event",
        "name": "AuditAnchored",
        "inputs": [
            {"name": "auditId", "type": "bytes32", "indexed": True},
            {"name": "agentId", "type": "bytes32", "indexed": False},
            {"name": "outputDigest", "type": "bytes32", "indexed": False},
            {"name": "timestamp", "type": "uint64", "indexed": False},
        ],
    },
]

_DIGEST_RE = re.compile(r"^(?:0x)?[0-9a-fA-F]{64}$")
_ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")
_GAS_MARGIN = 1.2  # same 20% margin the official SDK applies


def _keccak(payload: bytes) -> bytes:
    from eth_utils import keccak

    return keccak(payload)


def audit_key_bytes32(audit_id: str) -> bytes:
    """``keccak256(utf8("QuantTrust/audit/v1:" + uuid))``."""
    if not audit_id or not audit_id.strip():
        raise ChainPayloadError("audit id is empty")
    return _keccak((AUDIT_KEY_PREFIX + audit_id).encode("utf-8"))


def agent_key_bytes32(agent_id: str) -> bytes:
    """``keccak256(utf8("QuantTrust/agent/v1:" + uuid))``."""
    if not agent_id or not agent_id.strip():
        raise ChainPayloadError("agent id is empty")
    return _keccak((AGENT_KEY_PREFIX + agent_id).encode("utf-8"))


def digest_bytes32(output_digest: str) -> bytes:
    """The raw 32-byte SHA-256 digest (hex text accepted, hex decoding done)."""
    if not isinstance(output_digest, str) or not _DIGEST_RE.match(output_digest):
        raise ChainPayloadError("output digest must be 32 hex-encoded bytes")
    raw = bytes.fromhex(output_digest.removeprefix("0x"))
    if raw == b"\x00" * 32:
        raise ChainPayloadError("output digest must not be all zeros")
    return raw


def _coerce_timestamp(timestamp: int) -> int:
    value = int(timestamp)
    if value <= 0:
        raise ChainPayloadError("timestamp must be a positive epoch second")
    if value > 2**64 - 1:
        raise ChainPayloadError("timestamp does not fit in uint64")
    return value


class MEChainAdapter(ChainAdapter):
    name = "me_network"
    is_mock = False

    def __init__(
        self,
        w3: Any,
        expected_chain_id: int,
        contract_address: str | None = None,
        *,
        private_key: str | None = None,
        allow_write: bool = False,
        receipt_timeout: float = 60.0,
    ) -> None:
        # ``w3`` is a web3.Web3-like object exposing ``eth`` and ``to_checksum_address``.
        # Tests inject a stub with the same surface; nothing else is assumed.
        self._w3 = w3
        self._expected_chain_id = expected_chain_id
        self._contract_address = (
            self._checksum(contract_address) if contract_address else None
        )
        self._private_key = private_key
        self._allow_write = allow_write
        self._receipt_timeout = receipt_timeout
        self._contract_cache: Any = None

    # --- construction ---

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
        private_key = (
            settings.evm_private_key.get_secret_value()
            if settings.evm_private_key is not None
            else None
        )
        return cls(
            w3,
            settings.evm_chain_id,
            settings.evm_contract_address,
            private_key=private_key,
            allow_write=settings.allow_live_chain_write,
            receipt_timeout=settings.evm_receipt_timeout_seconds,
        )

    @staticmethod
    def _checksum(address: str) -> str:
        if not _ADDRESS_RE.match(address):
            raise ChainConfigError(
                "QT_EVM_CONTRACT_ADDRESS must be a 20-byte 0x address."
            )
        from web3 import Web3

        try:
            return Web3.to_checksum_address(address)
        except Exception as exc:  # noqa: BLE001 - bad checksum is a config error
            raise ChainConfigError(
                "QT_EVM_CONTRACT_ADDRESS is not a valid checksummed address."
            ) from exc

    # --- capability reporting ---

    @property
    def contract_configured(self) -> bool:
        return self._contract_address is not None

    @property
    def signer_configured(self) -> bool:
        return bool(self._private_key)

    @property
    def chain_write_available(self) -> bool:
        """True only when every prerequisite for a broadcast is present.

        The UI reads this to decide between ``READ-ONLY`` and ``WRITES ENABLED``;
        it must never be derived from "a key exists" alone.
        """
        return bool(
            self.contract_configured
            and self.signer_configured
            and self._allow_write
        )

    # --- read path ---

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

    def _contract(self) -> Any:
        if not self._contract_address:
            raise ChainConfigError(
                "QT_EVM_CONTRACT_ADDRESS is required to read or write audit anchors."
            )
        if self._contract_cache is None:
            try:
                factory = self._w3.eth.contract
                self._contract_cache = factory(
                    address=self._contract_address, abi=AUDIT_ANCHOR_ABI
                )
            except Exception as exc:  # noqa: BLE001 - convert to a typed error
                raise ChainRpcError("contract_init") from exc
        return self._contract_cache

    def read_audit(self, audit_id: str) -> dict | None:
        """Read one anchored record from the contract. ``None`` if not anchored."""
        contract = self._contract()
        key = audit_key_bytes32(audit_id)
        try:
            exists = bool(contract.functions.auditExists(key).call())
            if not exists:
                return None
            agent_id_raw, digest_raw, timestamp = contract.functions.getAudit(key).call()
        except ChainPayloadError:
            raise
        except Exception as exc:  # noqa: BLE001 - convert to a typed error
            raise ChainRpcError("getAudit") from exc
        return {
            "audit_id": audit_id,
            "agent_id_key": "0x" + bytes(agent_id_raw).hex(),
            "output_digest": bytes(digest_raw).hex(),
            "timestamp": int(timestamp),
            "is_mock": False,
            "source": f"me_network:{self._contract_address}",
        }

    # --- write path (audit anchors only) ---

    def _signer_address(self) -> str:
        if not self._private_key:
            raise ChainWriteDisabled("no signer key configured")
        from eth_account import Account

        try:
            return Account.from_key(self._private_key).address
        except Exception as exc:  # noqa: BLE001 - never echo the key
            raise ChainWriteDisabled("the configured signer key is unusable") from exc

    def _fee_fields(self) -> dict[str, int]:
        """EIP-1559 fields when the chain exposes a base fee, else legacy gas price."""
        try:
            latest = self._w3.eth.get_block("latest")
            base_fee = latest.get("baseFeePerGas")
            gas_price = int(self._w3.eth.gas_price)
        except Exception as exc:  # noqa: BLE001
            raise ChainRpcError("eth_gasPrice") from exc
        if base_fee is None:
            return {"gasPrice": gas_price}
        tip = max(gas_price, 1)
        return {
            "maxPriorityFeePerGas": tip,
            "maxFeePerGas": 2 * int(base_fee) + tip,
        }

    def _ensure_writable(self) -> None:
        if not self._allow_write:
            raise ChainWriteDisabled(
                "QT_ALLOW_LIVE_CHAIN_WRITE is false (writes are denied by default)"
            )
        if not self._contract_address:
            raise ChainWriteDisabled("QT_EVM_CONTRACT_ADDRESS is not set")
        if not self._private_key:
            raise ChainWriteDisabled("QT_EVM_PRIVATE_KEY is not set")

    def anchor_audit(
        self, audit_id: str, agent_id: str, output_digest: str, timestamp: int
    ) -> AnchorReceipt:
        """Anchor one audit digest, then verify it by reading the record back.

        Raises instead of returning a receipt unless the record is on chain and
        matches the payload exactly.
        """
        self._ensure_writable()
        key = audit_key_bytes32(audit_id)
        agent_key = agent_key_bytes32(agent_id)
        digest = digest_bytes32(output_digest)
        ts = _coerce_timestamp(timestamp)

        # Preflight: wrong chain or missing code must abort before signing.
        self.validate()
        contract = self._contract()
        sender = self._signer_address()

        # The contract makes an exact duplicate a no-op (first write wins), so
        # check first instead of paying gas to prove it. A conflict must not be
        # sent either: it would revert.
        existing = self.read_audit(audit_id)
        if existing is not None:
            same = (
                existing["agent_id_key"] == "0x" + agent_key.hex()
                and existing["output_digest"] == digest.hex()
            )
            if not same:
                raise ChainReadbackMismatch(
                    "audit id is already anchored with different data; the "
                    "contract would revert with ConflictingAudit"
                )
            return AnchorReceipt(
                tx_hash="",
                event_ref="",
                status="already_anchored",
                is_mock=False,
            )

        try:
            function = contract.functions.anchorAudit(key, agent_key, digest, ts)
            gas_estimate = int(function.estimate_gas({"from": sender}))
            # Build from the function so `to` and `data` are always included:
            # a hand-assembled dict once produced a data-less transaction that
            # "succeeded" without anchoring anything.
            transaction: dict[str, Any] = function.build_transaction(
                {
                    "from": sender,
                    "chainId": self._expected_chain_id,
                    "nonce": int(self._w3.eth.get_transaction_count(sender, "pending")),
                    "gas": int(gas_estimate * _GAS_MARGIN),
                    **self._fee_fields(),
                }
            )
        except (ChainWriteDisabled, ChainPayloadError):
            raise
        except Exception as exc:  # noqa: BLE001 - convert to a typed error
            # A revert during gas estimation is a deterministic contract
            # rejection (e.g. NotWriter): report it as a failed call and never
            # send the transaction.
            if type(exc).__name__ in {"ContractLogicError", "ContractCustomError"}:
                raise ChainTxFailed(
                    "<not sent>", "gas estimation reverted; nothing was sent"
                ) from exc
            raise ChainRpcError("anchorAudit_build") from exc

        from eth_account import Account

        try:
            signed = Account.sign_transaction(transaction, self._private_key)
            raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
            tx_hash_hex = self._w3.eth.send_raw_transaction(raw).to_0x_hex()
        except Exception as exc:  # noqa: BLE001 - never echo the key
            raise ChainTxFailed("<unsigned>", f"could not send: {type(exc).__name__}") from exc

        receipt = self._await_receipt(tx_hash_hex)
        if receipt.get("status") != 1:
            raise ChainTxFailed(tx_hash_hex, "receipt status is 0 (reverted)")

        # Verify by readback: a mined transaction is not proof of a new anchor.
        record = self.read_audit(audit_id)
        if record is None:
            raise ChainReadbackMismatch(
                "the transaction succeeded but the audit id is not present on chain"
            )
        if record["output_digest"] != digest.hex():
            raise ChainReadbackMismatch("the on-chain digest differs from the payload")
        if record["agent_id_key"] != "0x" + agent_key.hex():
            raise ChainReadbackMismatch("the on-chain agent key differs from the payload")
        if record["timestamp"] != ts:
            raise ChainReadbackMismatch("the on-chain timestamp differs from the payload")

        return AnchorReceipt(
            tx_hash=tx_hash_hex,
            event_ref=f"AuditAnchored[{_first_log_index(receipt)}]",
            status="confirmed",
            is_mock=False,
        )

    def _await_receipt(self, tx_hash_hex: str) -> Any:
        try:
            return self._w3.eth.wait_for_transaction_receipt(
                tx_hash_hex, timeout=self._receipt_timeout
            )
        except ChainReceiptTimeout:
            raise
        except Exception as exc:  # noqa: BLE001 - timeout vs RPC failure
            name = type(exc).__name__.lower()
            if "timeout" in name or "timeout" in str(exc).lower():
                raise ChainReceiptTimeout(tx_hash_hex, self._receipt_timeout) from exc
            raise ChainRpcError("eth_getTransactionReceipt") from exc

    # --- identity/permission writes stay off-chain by design ---

    def anchor_agent(self, agent_id: str, metadata_hash: str) -> AnchorReceipt:
        raise ChainWriteNotImplemented(
            "anchor_agent (agent identity is off-chain by design; only audit "
            "commitments are anchored)"
        )

    def grant_permission(
        self,
        permission_id: str,
        agent_id: str,
        action_hash: str,
        resource_hash: str,
        expires_at: int,
    ) -> AnchorReceipt:
        raise ChainWriteNotImplemented(
            "grant_permission (permission state is off-chain and enforced by the "
            "backend; only audit commitments are anchored)"
        )

    def revoke_permission(self, permission_id: str) -> AnchorReceipt:
        raise ChainWriteNotImplemented(
            "revoke_permission (permission state is off-chain and enforced by the "
            "backend; only audit commitments are anchored)"
        )


def _first_log_index(receipt: Any) -> int:
    """Index of the anchor log, so the event reference is traceable."""
    logs = receipt.get("logs") or []
    return int(logs[0].get("logIndex", 0)) if logs else 0


__all__ = [
    "AGENT_KEY_PREFIX",
    "AUDIT_ANCHOR_ABI",
    "AUDIT_KEY_PREFIX",
    "MEChainAdapter",
    "agent_key_bytes32",
    "audit_key_bytes32",
    "digest_bytes32",
]
