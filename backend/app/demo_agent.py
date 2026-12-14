"""Deterministic demo research agent.

A deterministic, in-process demo agent that produces a fixed, fully
reproducible market-snapshot report for a whitelisted symbol. No wall-clock
time, randomness, UUIDs or request-scoped data enter the report, so the same
input always yields the same canonical bytes and SHA-256 digest.

The backend calls this function only AFTER authorization has passed. The agent
itself performs no permission checks and is treated as untrusted with respect
to permissions.
"""

from __future__ import annotations

_ALLOWED_SYMBOLS = frozenset({"QQQ"})

# Fixed sample data. Do not change these values after digests have been produced
# and committed, or previously-anchored digests will stop matching.
_SNAPSHOTS: dict[str, dict] = {
    "QQQ": {
        "as_of": "2026-01-15T00:00:00Z",
        "open": 100.0,
        "high": 105.0,
        "low": 99.0,
        "close": 104.0,
        "volume": 1_000_000,
    },
}


def analyze_public_market_snapshot(symbol: str) -> dict:
    """Return a deterministic market snapshot report for ``symbol``.

    Raises ``ValueError`` for symbols outside the whitelist.
    """
    symbol = (symbol or "").strip().upper()
    if symbol not in _ALLOWED_SYMBOLS:
        raise ValueError(
            f"Unsupported symbol '{symbol}'. Allowed: {', '.join(sorted(_ALLOWED_SYMBOLS))}."
        )

    snapshot = dict(_SNAPSHOTS[symbol])
    change_percent = round(
        (snapshot["close"] - snapshot["open"]) / snapshot["open"] * 100.0, 2
    )

    return {
        "schema_version": "1",
        "task": "analyze_public_market_snapshot",
        "symbol": symbol,
        "source": "deterministic_demo_snapshot",
        "snapshot": snapshot,
        "analysis": {
            "change_percent": change_percent,
            "summary": (
                f"{symbol} closed at {snapshot['close']} "
                f"({change_percent:+.2f}% vs open) in this deterministic demo snapshot."
            ),
        },
    }
