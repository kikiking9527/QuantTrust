from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class AnchorReceipt:
    tx_hash: str
    event_ref: str
    status: str
    is_mock: bool


class ChainAdapter(ABC):
    """Abstract chain interface.

    Implementations must never present mock data as a live chain record.
    """

    name: str
    is_mock: bool

    @abstractmethod
    def anchor_agent(self, agent_id: str, metadata_hash: str) -> AnchorReceipt: ...

    @abstractmethod
    def grant_permission(
        self,
        permission_id: str,
        agent_id: str,
        action_hash: str,
        resource_hash: str,
        expires_at: int,
    ) -> AnchorReceipt: ...

    @abstractmethod
    def revoke_permission(self, permission_id: str) -> AnchorReceipt: ...

    @abstractmethod
    def anchor_audit(
        self, audit_id: str, agent_id: str, output_digest: str, timestamp: int
    ) -> AnchorReceipt: ...

    @abstractmethod
    def read_audit(self, audit_id: str) -> dict | None: ...
