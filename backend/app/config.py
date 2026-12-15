from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="QT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///./quanttrust.db"
    chain_adapter: str = "mock"
    allow_mock_chain: bool = True
    api_prefix: str = "/api"
    # Local-only single demo owner bound on the server. This is NOT production
    # authentication: there is no credential check, and the owner is never
    # accepted from client/agent input.
    demo_owner_id: str = "demo-owner"

    # ME Network (Ethermint) EVM adapter. Required only when
    # ``chain_adapter == "me_network"``; validated in MEChainAdapter.from_settings.
    evm_rpc_url: str | None = None
    evm_chain_id: int | None = None
    evm_contract_address: str | None = None
    evm_request_timeout_seconds: float = 10.0
    # Live writes are denied by default: a broadcast needs BOTH a signer key and
    # this explicit opt-in, mirroring ``allow_mock_chain``. Leaving it off keeps
    # the adapter read-only even if a key happens to be present.
    allow_live_chain_write: bool = False
    # Dedicated testnet signer. ``SecretStr`` keeps it out of reprs, logs and
    # tracebacks. Never commit a real key; load it from the environment.
    evm_private_key: SecretStr | None = None
    # Seconds to wait for a transaction receipt before failing as pending.
    evm_receipt_timeout_seconds: float = 60.0

    @field_validator("demo_owner_id")
    @classmethod
    def _validate_demo_owner_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("demo_owner_id must not be empty.")
        if value != value.strip():
            raise ValueError(
                "demo_owner_id must not have leading or trailing whitespace."
            )
        if len(value) > 128:
            raise ValueError("demo_owner_id must be at most 128 characters.")
        return value

    @field_validator("chain_adapter")
    @classmethod
    def _validate_chain_adapter(cls, value: str) -> str:
        # "me_network" is a recognized value that maps to the read-only EVM
        # adapter skeleton (no write path yet). It requires QT_EVM_RPC_URL and
        # QT_EVM_CHAIN_ID; missing configuration fails closed as "disabled".
        allowed = {"mock", "me_network"}
        if value not in allowed:
            raise ValueError(
                f"Unknown chain adapter '{value}'. Allowed: {', '.join(sorted(allowed))}."
            )
        return value

    @field_validator("evm_chain_id", mode="before")
    @classmethod
    def _empty_evm_chain_id_to_none(cls, value: object) -> object:
        # Treat an empty env var (e.g. QT_EVM_CHAIN_ID="") as unset so tests
        # and deployments can override a local .env with an empty value.
        if value == "" or value is None:
            return None
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
