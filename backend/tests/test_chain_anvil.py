"""End-to-end tests for the ME adapter write path against a local anvil chain.

These are **local EVM** tests, not ME Network evidence: anvil is a local
development chain. They prove that signing, broadcasting, receipt handling and
on-chain readback work as implemented, so the only untested variable left on the
real network is the network itself.

The anvil dev private key is parsed from anvil's own startup output instead of
being hardcoded, so no key material lives in the repository.

Skipped automatically when ``anvil`` or the compiled contract artifact is
unavailable (run ``forge build`` in ``contracts/`` first).
"""

from __future__ import annotations

import json
import re
import shutil
import socket
import subprocess
import threading
import time
import uuid
from pathlib import Path

import pytest

from app.chain.errors import (
    ChainReadbackMismatch,
    ChainTxFailed,
    WrongChainError,
)
from app.chain.me_network import MEChainAdapter

REPO_ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = (
    REPO_ROOT
    / "contracts"
    / "out"
    / "QuantTrustAuditAnchor.sol"
    / "QuantTrustAuditAnchor.json"
)
ANVIL = shutil.which("anvil")

pytestmark = pytest.mark.skipif(
    ANVIL is None or not ARTIFACT.exists(),
    reason="anvil or the compiled contract artifact is unavailable",
)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_rpc(url: str, timeout: float = 20.0) -> None:
    import httpx

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            resp = httpx.post(
                url,
                json={"jsonrpc": "2.0", "id": 1, "method": "eth_chainId", "params": []},
                timeout=2,
            )
            if resp.status_code == 200:
                return
        except Exception:  # noqa: BLE001 - the node is still starting
            pass
        time.sleep(0.1)
    raise RuntimeError("anvil did not start")


@pytest.fixture(scope="module")
def anvil_chain():
    """Start one anvil instance (chain ID 400) for the whole module."""
    port = _free_port()
    proc = subprocess.Popen(
        [ANVIL or "anvil", "--port", str(port), "--chain-id", "400"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        # Read until the node is listening; the dev key is printed in the same
        # output and is a throwaway anvil value, never a real secret.
        lines: list[str] = []
        deadline = time.monotonic() + 20
        key_match = None
        while time.monotonic() < deadline:
            line = proc.stdout.readline() if proc.stdout else ""
            if not line:
                break
            lines.append(line)
            key_match = key_match or re.match(r"^\(0\) (0x[0-9a-fA-F]{64})$", line.strip())
            if "Listening on" in line:
                break
        # Drain remaining stdout so anvil cannot block on a full OS pipe buffer
        # (notably 4 KB on Windows) while later RPC calls log to stdout.
        if proc.stdout is not None:
            threading.Thread(target=proc.stdout.read, daemon=True).start()
        url = f"http://127.0.0.1:{port}"
        _wait_for_rpc(url)
        if key_match is None:
            raise RuntimeError("anvil did not print a dev private key")
        yield {"url": url, "chain_id": 400, "private_key": key_match.group(1)}
    finally:
        proc.terminate()
        proc.wait(timeout=10)


@pytest.fixture(scope="module")
def deployed(anvil_chain):
    """Deploy the anchor contract on anvil; owner = writer = anvil account 0."""
    from eth_account import Account
    from web3 import Web3

    w3 = Web3(Web3.HTTPProvider(anvil_chain["url"]))
    account = Account.from_key(anvil_chain["private_key"])
    artifact = json.loads(ARTIFACT.read_text())
    factory = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"]["object"])
    tx = factory.constructor(account.address).build_transaction(
        {
            "from": account.address,
            "nonce": w3.eth.get_transaction_count(account.address),
            "chainId": anvil_chain["chain_id"],
            "gas": 2_000_000,
            **anvil_chain.get("fees", {}),
        }
    )
    signed = Account.sign_transaction(tx, anvil_chain["private_key"])
    raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
    receipt = w3.eth.wait_for_transaction_receipt(w3.eth.send_raw_transaction(raw))
    assert receipt["status"] == 1
    return {**anvil_chain, "address": receipt["contractAddress"], "w3": w3}


def _adapter(deployed, *, private_key: str | None = None, chain_id: int | None = None):
    return MEChainAdapter(
        deployed["w3"],
        chain_id if chain_id is not None else deployed["chain_id"],
        deployed["address"],
        private_key=private_key or deployed["private_key"],
        allow_write=True,
        receipt_timeout=15,
    )


def _new_ids() -> tuple[str, str, str]:
    return str(uuid.uuid4()), str(uuid.uuid4()), "ab" * 32


def test_anchor_audit_is_confirmed_and_reads_back(deployed) -> None:
    adapter = _adapter(deployed)
    audit_id, agent_id, digest = _new_ids()

    receipt = adapter.anchor_audit(audit_id, agent_id, digest, 1_767_000_000)

    assert receipt.is_mock is False
    assert receipt.status == "confirmed"
    assert re.fullmatch(r"0x[0-9a-f]{64}", receipt.tx_hash)
    assert receipt.event_ref.startswith("AuditAnchored[")

    record = adapter.read_audit(audit_id)
    assert record is not None
    assert record["output_digest"] == digest
    assert record["timestamp"] == 1_767_000_000
    assert record["is_mock"] is False


def test_duplicate_anchor_is_a_noop_and_keeps_first_timestamp(deployed) -> None:
    adapter = _adapter(deployed)
    audit_id, agent_id, digest = _new_ids()
    first = adapter.anchor_audit(audit_id, agent_id, digest, 1_767_000_001)
    assert first.status == "confirmed"

    # Same payload again: the contract would no-op, so the adapter must not send.
    second = adapter.anchor_audit(audit_id, agent_id, digest, 1_767_000_999)
    assert second.status == "already_anchored"
    assert second.tx_hash == ""

    record = adapter.read_audit(audit_id)
    assert record is not None
    # First write wins: the later timestamp did not overwrite the record.
    assert record["timestamp"] == 1_767_000_001


def test_conflicting_anchor_is_rejected_before_sending(deployed) -> None:
    adapter = _adapter(deployed)
    audit_id, agent_id, _ = _new_ids()
    adapter.anchor_audit(audit_id, agent_id, "cd" * 32, 1_767_000_002)

    with pytest.raises(ChainReadbackMismatch):
        adapter.anchor_audit(audit_id, agent_id, "ef" * 32, 1_767_000_003)


def test_wrong_chain_id_refuses_to_sign(deployed) -> None:
    adapter = _adapter(deployed, chain_id=2404)
    audit_id, agent_id, digest = _new_ids()

    with pytest.raises(WrongChainError):
        adapter.anchor_audit(audit_id, agent_id, digest, 1_767_000_004)

    # Nothing was written: the same audit id is still absent.
    assert _adapter(deployed).read_audit(audit_id) is None


def test_non_writer_signer_is_rejected_by_the_contract(deployed) -> None:
    """Access control holds end to end: a funded non-writer still cannot anchor."""
    from eth_account import Account

    stranger_key = "0x" + "42" * 32
    stranger = Account.from_key(stranger_key)
    # Fund the stranger so the failure is the contract's onlyWriter gate, not gas.
    deployed["w3"].eth.send_transaction(
        {
            "from": Account.from_key(deployed["private_key"]).address,
            "to": stranger.address,
            "value": 10**18,
        }
    )
    adapter = _adapter(deployed, private_key=stranger_key)
    audit_id, agent_id, digest = _new_ids()

    with pytest.raises(ChainTxFailed):
        adapter.anchor_audit(audit_id, agent_id, digest, 1_767_000_005)
    assert _adapter(deployed).read_audit(audit_id) is None


def test_read_audit_returns_none_for_unknown_id(deployed) -> None:
    assert _adapter(deployed).read_audit(str(uuid.uuid4())) is None


def test_verify_requires_onchain_readback_not_the_tx_hash(deployed, tmp_path) -> None:
    """``verified`` must come from reading the contract, never from a stored hash."""
    import hashlib
    import json

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.config import Settings
    from app.db import Agent, AuditEvent, Base, Report
    from app.services.audit import AuditService

    adapter = _adapter(deployed)
    engine = create_engine(f"sqlite:///{tmp_path / 'chain.db'}")
    Base.metadata.create_all(engine)

    audit_id, agent_id = str(uuid.uuid4()), str(uuid.uuid4())
    canonical = json.dumps({"symbol": "QQQ", "score": 1}, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode()).hexdigest()

    anchored = adapter.anchor_audit(audit_id, agent_id, digest, 1_767_000_010)
    assert anchored.status == "confirmed"

    settings = Settings(chain_adapter="me_network")
    service = AuditService(adapter_factory=lambda _: adapter, settings_factory=lambda: settings)

    with Session(engine) as session:
        session.add(Agent(id=agent_id, owner_id="demo-owner", name="demo"))
        session.add(
            AuditEvent(
                id=audit_id,
                agent_id=agent_id,
                action="report:create",
                resource="QQQ",
                outcome="success",
                report_sha256=digest,
                chain_status="confirmed",
                chain_tx_hash=anchored.tx_hash,
                idempotency_key="k1",
            )
        )
        report = Report(audit_id=audit_id, canonical_json=canonical)
        session.add(report)
        session.commit()

        result = service.verify(session, audit_id, "demo-owner")
        assert result["chain_status"] == "confirmed"
        assert result["is_mock"] is False
        assert result["digest_match"] is True
        assert result["onchain_verified"] is True
        assert result["onchain_digest"] == digest
        assert result["verified"] is True
        assert result["verification_scope"] == "onchain_and_offchain"

        # Tampering with the stored report must break verification even though
        # the transaction hash and on-chain record are untouched.
        report.canonical_json = json.dumps({"symbol": "QQQ", "score": 2}, separators=(",", ":"))
        session.commit()
        tampered = service.verify(session, audit_id, "demo-owner")
        assert tampered["digest_match"] is False
        assert tampered["verified"] is False

        # A stored digest that differs from the anchored one can never verify,
        # even when the local report matches its own stored digest.
        report.canonical_json = canonical
        event = session.get(AuditEvent, audit_id)
        assert event is not None
        event.report_sha256 = "ff" * 32
        session.commit()
        mismatched = service.verify(session, audit_id, "demo-owner")
        assert mismatched["digest_match"] is False
        assert mismatched["onchain_verified"] is False
        assert mismatched["verified"] is False

        # With the anchor marked failed, no chain read is attempted and the
        # result must not claim any on-chain verification.
        event.report_sha256 = digest
        event.chain_status = "failed"
        session.commit()
        failed = service.verify(session, audit_id, "demo-owner")
        assert failed["onchain_verified"] is False
        assert failed["verified"] is False
