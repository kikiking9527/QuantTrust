from typing import Literal

from ..config import Settings
from .base import AnchorReceipt, ChainAdapter
from .errors import ChainError
from .me_network import MEChainAdapter
from .mock import MockChainAdapter


def get_chain_adapter(settings: Settings) -> ChainAdapter:
    if settings.chain_adapter == "mock":
        if not settings.allow_mock_chain:
            raise RuntimeError("Mock chain adapter is disabled by configuration.")
        return MockChainAdapter()
    if settings.chain_adapter == "me_network":
        # Fails closed: raises ChainConfigError if QT_EVM_RPC_URL /
        # QT_EVM_CHAIN_ID are missing. Reads are always available; writes need a
        # contract address, a signer key and QT_ALLOW_LIVE_CHAIN_WRITE=true.
        return MEChainAdapter.from_settings(settings)
    raise RuntimeError(f"Unknown chain adapter '{settings.chain_adapter}'.")


def chain_mode(settings: Settings) -> Literal["mock", "disabled", "live"]:
    """Effective chain mode: 'mock', 'live' or 'disabled'.

    Single source of truth: delegates to :func:`get_chain_adapter`. 'live' means
    a real-chain adapter is configured; 'disabled' means the configuration
    cannot produce a working adapter.
    """
    try:
        adapter = get_chain_adapter(settings)
    except (RuntimeError, ChainError):
        return "disabled"
    return "mock" if adapter.is_mock else "live"


def chain_write_available(settings: Settings) -> bool:
    """Whether an anchor could actually be written right now.

    Mock counts as writable (locally, clearly labelled MOCK). A live adapter is
    only writable when it has a contract address, a signer and an explicit
    opt-in, so this must never be inferred from the mode alone.
    """
    try:
        adapter = get_chain_adapter(settings)
    except (RuntimeError, ChainError):
        return False
    return bool(getattr(adapter, "chain_write_available", False))


__all__ = [
    "AnchorReceipt",
    "ChainAdapter",
    "MockChainAdapter",
    "MEChainAdapter",
    "get_chain_adapter",
    "chain_mode",
    "chain_write_available",
]
