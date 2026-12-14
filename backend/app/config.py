from functools import lru_cache

from pydantic import field_validator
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

    @field_validator("chain_adapter")
    @classmethod
    def _validate_chain_adapter(cls, value: str) -> str:
        # "me_network" is a recognized but unimplemented value; it must never be
        # presented as a live chain. Anything else is a configuration error.
        allowed = {"mock", "me_network"}
        if value not in allowed:
            raise ValueError(
                f"Unknown chain adapter '{value}'. Allowed: {', '.join(sorted(allowed))}."
            )
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
