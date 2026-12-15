"""Local, in-memory chain adapter for development only.

Every receipt is explicitly marked ``is_mock=True`` and uses a ``MOCK``
prefixed hash so it can never be mistaken for a real transaction.
"""

from .base import AnchorReceipt, ChainAdapter
from ..db import new_id


class MockChainAdapter(ChainAdapter):
    name = "mock"
    is_mock = True
    # Local writes always "work"; the receipts are explicitly MOCK-prefixed.
    chain_write_available = True

    def __init__(self) -> None:
        self._audits: dict[str, dict] = {}

    def _receipt(self) -> AnchorReceipt:
        ref = new_id()
        return AnchorReceipt(
            tx_hash=f"MOCK-tx-{ref}",
            event_ref=f"MOCK-event-{ref}",
            status="mock",
            is_mock=True,
        )

    def anchor_agent(self, agent_id: str, metadata_hash: str) -> AnchorReceipt:
        return self._receipt()

    def grant_permission(
        self,
        permission_id: str,
        agent_id: str,
        action_hash: str,
        resource_hash: str,
        expires_at: int,
    ) -> AnchorReceipt:
        return self._receipt()

    def revoke_permission(self, permission_id: str) -> AnchorReceipt:
        return self._receipt()

    def anchor_audit(
        self, audit_id: str, agent_id: str, output_digest: str, timestamp: int
    ) -> AnchorReceipt:
        receipt = self._receipt()
        self._audits[audit_id] = {
            "audit_id": audit_id,
            "agent_id": agent_id,
            "output_digest": output_digest,
            "timestamp": timestamp,
            "tx_hash": receipt.tx_hash,
            "is_mock": True,
        }
        return receipt

    def read_audit(self, audit_id: str) -> dict | None:
        return self._audits.get(audit_id)
