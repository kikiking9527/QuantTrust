"""Typed chain-adapter errors.

Callers see stable error codes instead of library-specific exceptions. No error
message may contain private keys, mnemonic phrases, RPC URLs, or other secret or
sensitive material.
"""


class ChainError(Exception):
    """Base class for chain adapter errors."""

    code = "chain_error"


class ChainConfigError(ChainError):
    """Configuration missing or invalid; the adapter cannot be enabled."""

    code = "chain_config_error"


class WrongChainError(ChainError):
    code = "wrong_chain"

    def __init__(self, expected: int, observed: int) -> None:
        super().__init__(
            f"Expected EVM chain ID {expected}, but endpoint returned {observed}."
        )
        self.expected = expected
        self.observed = observed


class ContractNotFoundError(ChainError):
    code = "contract_not_found"

    def __init__(self, address: str) -> None:
        super().__init__(f"No contract code at address {address}.")
        self.address = address


class ChainRpcError(ChainError):
    """A read-only RPC call failed (connection, RPC, or invalid argument).

    The message intentionally omits the RPC URL, which may contain credentials.
    """

    code = "chain_rpc_error"

    def __init__(self, operation: str) -> None:
        super().__init__(f"Chain RPC call '{operation}' failed.")
        self.operation = operation


class ChainWriteNotImplemented(ChainError):
    """The live write path is not implemented yet (read-only skeleton)."""

    code = "chain_write_not_implemented"

    def __init__(self, method: str) -> None:
        super().__init__(
            f"{method} is not implemented: the ME adapter is read-only for now."
        )
        self.method = method


class ChainReadNotImplemented(ChainError):
    """The live read path (contract state) is not implemented yet."""

    code = "chain_read_not_implemented"

    def __init__(self, method: str) -> None:
        super().__init__(f"{method} is not implemented: no contract is deployed yet.")
        self.method = method


class ChainWriteDisabled(ChainError):
    """A live write was requested but the deployment is not configured for it.

    Fail closed: a broadcast requires an RPC URL, a chain ID, a contract
    address, a signer key, and ``allow_live_chain_write``. Any missing piece
    means we do not send anything.
    """

    code = "chain_write_disabled"

    def __init__(self, missing: str) -> None:
        super().__init__(f"Live chain writes are disabled: {missing}.")
        self.missing = missing


class ChainPayloadError(ChainError):
    """The payload to anchor is malformed (bad digest, empty ID, bad timestamp)."""

    code = "chain_payload_error"

    def __init__(self, detail: str) -> None:
        super().__init__(f"Invalid anchor payload: {detail}.")
        self.detail = detail


class ChainTxFailed(ChainError):
    """The transaction was mined but failed (or could not be sent)."""

    code = "chain_tx_failed"

    def __init__(self, tx_hash: str, detail: str) -> None:
        super().__init__(f"Transaction {tx_hash} failed: {detail}.")
        self.tx_hash = tx_hash
        self.detail = detail


class ChainReceiptTimeout(ChainError):
    """No receipt arrived within the configured timeout; state is NOT confirmed."""

    code = "chain_receipt_timeout"

    def __init__(self, tx_hash: str, seconds: float) -> None:
        super().__init__(
            f"No receipt for {tx_hash} within {seconds:.0f}s; the anchor is not "
            "confirmed and must not be reported as anchored."
        )
        self.tx_hash = tx_hash
        self.seconds = seconds


class ChainReadbackMismatch(ChainError):
    """The chain state does not match what we intended to write."""

    code = "chain_readback_mismatch"

    def __init__(self, detail: str) -> None:
        super().__init__(f"On-chain readback mismatch: {detail}.")
        self.detail = detail


__all__ = [
    "ChainError",
    "ChainConfigError",
    "WrongChainError",
    "ContractNotFoundError",
    "ChainRpcError",
    "ChainWriteNotImplemented",
    "ChainReadNotImplemented",
    "ChainWriteDisabled",
    "ChainPayloadError",
    "ChainTxFailed",
    "ChainReceiptTimeout",
    "ChainReadbackMismatch",
]
