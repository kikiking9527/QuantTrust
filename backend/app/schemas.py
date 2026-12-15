"""Pydantic request/response schemas for identity and scoped permissions.

All models use ``extra="forbid"`` so clients cannot smuggle server-controlled
fields (such as ``owner_id``) through the request body.
"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

# Trimmed, non-empty, bounded strings. ``strip_whitespace`` runs before the
# min/max length checks, so a value of only spaces is rejected as empty.
NameStr = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
DescriptionStr = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=10000)
]
VersionStr = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
]
ActionStr = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
ResourceStr = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
CapabilityStr = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class AgentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameStr
    description: DescriptionStr = ""
    version: VersionStr = "0.1.0"
    capabilities: list[CapabilityStr] = []


class AgentRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    owner_id: str
    name: str
    description: str
    version: str
    capabilities: list[str]
    status: Literal["active", "disabled"]
    created_at: datetime
    chain_agent_id: str | None = None
    chain_tx_hash: str | None = None
    chain_mode: Literal["mock", "disabled", "live"] = "mock"


class PermissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: ActionStr
    resource: ResourceStr
    expires_at: datetime | None = None

    @field_validator("expires_at")
    @classmethod
    def _expires_at_aware(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("expires_at must be timezone-aware (e.g. UTC).")
        return value


class PermissionRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    agent_id: str
    owner_id: str
    action: str
    resource: str
    expires_at: datetime | None = None
    revoked_at: datetime | None = None
    created_at: datetime
    chain_permission_ref: str | None = None
    chain_tx_hash: str | None = None
    chain_mode: Literal["mock", "disabled", "live"] = "mock"


IdempotencyKey = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]


class TaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: Literal["analyze_public_market_snapshot"]
    symbol: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)
    ]
    idempotency_key: IdempotencyKey

    @field_validator("symbol")
    @classmethod
    def _symbol_whitelist(cls, value: str) -> str:
        value = value.strip().upper()
        if value != "QQQ":
            raise ValueError("symbol must be one of: QQQ")
        return value


class AuditRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    agent_id: str
    action: str
    resource: str
    outcome: Literal["success", "denied"]
    reason: str | None = None
    permission_id: str | None = None
    authorization: list[dict] | None = None
    report: dict | None = None
    report_sha256: str
    created_at: datetime
    chain_status: Literal["offchain", "mock", "confirmed", "failed"]
    chain_tx_hash: str | None = None
    chain_event_ref: str | None = None
    is_mock: bool


class TaskResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report: dict
    audit: AuditRead
    chain_status: Literal["offchain", "mock", "confirmed", "failed"]
    is_mock: bool


class VerifyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    audit_id: str
    chain_status: Literal["offchain", "mock", "confirmed", "failed"]
    is_mock: bool
    digest_match: bool
    verified: bool
    verification_scope: str = "local_mock_and_offchain"
    stored_digest: str
    recomputed_digest: str | None = None
    has_mock_anchor: bool
    # Independent chain check: reads the record back from the contract and
    # compares the anchored digest with the stored one. False whenever the
    # anchor is mock, failed, or absent — never assumed from a transaction hash.
    onchain_verified: bool = False
    onchain_digest: str | None = None
    onchain_error: str | None = None
    message: str | None = None
