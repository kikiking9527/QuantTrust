"""Unit tests for the deterministic on-chain key encoding.

The expected values are independent vectors produced by Foundry's ``cast keccak``
(not by the code under test), so a change to the prefix or the encoding fails
here instead of silently making on-chain keys unmatchable.
"""

import pytest

from app.chain.errors import ChainPayloadError
from app.chain.me_network import (
    AGENT_KEY_PREFIX,
    AUDIT_KEY_PREFIX,
    agent_key_bytes32,
    audit_key_bytes32,
    digest_bytes32,
)

UUID = "6f1c2f9e-3f0b-4c55-9d2a-1b7c8e9f0a11"


def test_prefixes_are_exact() -> None:
    assert AUDIT_KEY_PREFIX == "QuantTrust/audit/v1:"
    assert AGENT_KEY_PREFIX == "QuantTrust/agent/v1:"


def test_audit_key_matches_cast_keccak_vector() -> None:
    # cast keccak "QuantTrust/audit/v1:6f1c2f9e-..."
    assert audit_key_bytes32(UUID).hex() == (
        "a2494f0d18791ac02db392f78b3cf845bea05566063fec64d7c75b11a5eb65e9"
    )


def test_agent_key_matches_cast_keccak_vector() -> None:
    # cast keccak "QuantTrust/agent/v1:6f1c2f9e-..."
    assert agent_key_bytes32(UUID).hex() == (
        "8de01fc88af624209e3c67cbd1b91d43ee6015e486356e1f7493400be446612c"
    )


def test_domain_prefixes_prevent_collision() -> None:
    assert audit_key_bytes32(UUID) != agent_key_bytes32(UUID)


def test_keys_are_32_bytes() -> None:
    assert len(audit_key_bytes32(UUID)) == 32
    assert len(agent_key_bytes32(UUID)) == 32


@pytest.mark.parametrize("bad", ["", "   "])
def test_empty_ids_are_rejected(bad: str) -> None:
    with pytest.raises(ChainPayloadError):
        audit_key_bytes32(bad)
    with pytest.raises(ChainPayloadError):
        agent_key_bytes32(bad)


def test_digest_accepts_64_hex_chars_with_or_without_prefix() -> None:
    raw = "ab" * 32
    assert digest_bytes32(raw) == bytes.fromhex(raw)
    assert digest_bytes32("0x" + raw) == bytes.fromhex(raw)


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "abcd",
        "zz" * 32,
        "0x" + "00" * 32,  # all-zero digest
        "00" * 33,
    ],
)
def test_bad_digests_are_rejected(bad: str) -> None:
    with pytest.raises(ChainPayloadError):
        digest_bytes32(bad)
