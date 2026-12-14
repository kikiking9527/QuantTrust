"""Typed chain-adapter errors.

Callers see stable error codes instead of library-specific exceptions. No error
message may contain private keys, mnemonic phrases, or other secret material.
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


class ChainWriteNotImplemented(ChainError):
    """The live write path is not implemented yet (read-only skeleton)."""

    code = "chain_write_not_implemented"

    def __init__(self, method: str) -> None:
        super().__init__(
            f"{method} is not implemented: the ME adapter is read-only for now."
        )
        self.method = method


__all__ = [
    "ChainError",
    "ChainConfigError",
    "WrongChainError",
    "ContractNotFoundError",
    "ChainWriteNotImplemented",
]
