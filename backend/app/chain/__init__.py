from typing import Literal

from ..config import Settings
from .base import AnchorReceipt, ChainAdapter
from .mock import MockChainAdapter


def get_chain_adapter(settings: Settings) -> ChainAdapter:
    if settings.chain_adapter == "mock":
        if not settings.allow_mock_chain:
            raise RuntimeError("Mock chain adapter is disabled by configuration.")
        return MockChainAdapter()
    if settings.chain_adapter == "me_network":
        # The live ME Network adapter is gated on verified network parameters
        # (see docs/ME_NETWORK_NOTES.md). Refuse rather than guess.
        raise RuntimeError(
            "ME Network adapter is not implemented yet. Verify network "
            "parameters in docs/ME_NETWORK_NOTES.md before enabling live writes."
        )
    raise RuntimeError(f"Unknown chain adapter '{settings.chain_adapter}'.")


def chain_mode(settings: Settings) -> Literal["mock", "disabled"]:
    """Effective chain mode: 'mock' or 'disabled'.

    Single source of truth: delegates to :func:`get_chain_adapter`. There is no
    live adapter yet, so the mode can never be 'live'; a configuration that
    cannot produce a working adapter reports 'disabled'.
    """
    try:
        adapter = get_chain_adapter(settings)
    except RuntimeError:
        return "disabled"
    return "mock" if adapter.is_mock else "disabled"


__all__ = [
    "AnchorReceipt",
    "ChainAdapter",
    "MockChainAdapter",
    "get_chain_adapter",
    "chain_mode",
]
