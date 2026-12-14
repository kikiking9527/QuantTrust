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
        # QT_EVM_CHAIN_ID are missing. Read-only skeleton; no write path.
        return MEChainAdapter.from_settings(settings)
    raise RuntimeError(f"Unknown chain adapter '{settings.chain_adapter}'.")


def chain_mode(settings: Settings) -> Literal["mock", "disabled", "live"]:
    """Effective chain mode: 'mock', 'live' or 'disabled'.

    Single source of truth: delegates to :func:`get_chain_adapter`. 'live' means
    a real-chain adapter is configured (the ME read-only skeleton); 'disabled'
    means the configuration cannot produce a working adapter.
    """
    try:
        adapter = get_chain_adapter(settings)
    except (RuntimeError, ChainError):
        return "disabled"
    return "mock" if adapter.is_mock else "live"


__all__ = [
    "AnchorReceipt",
    "ChainAdapter",
    "MockChainAdapter",
    "MEChainAdapter",
    "get_chain_adapter",
    "chain_mode",
]
