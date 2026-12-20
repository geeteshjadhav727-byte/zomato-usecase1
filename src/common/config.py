"""Application settings loaded from environment / .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root: .../Zomato Use Case (parent of src/)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_PATH = PROJECT_ROOT / "data" / "processed" / "restaurants.parquet"


class Settings(BaseSettings):
    """Runtime configuration for ingestion, filtering, LLM, and API."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    llm_model: str = Field(
        default="openai/gpt-oss-120b",
        alias="LLM_MODEL",
    )
    llm_base_url: str = Field(
        default="https://api.groq.com/openai/v1",
        alias="LLM_BASE_URL",
    )

    data_path: Path = Field(default=DEFAULT_DATA_PATH, alias="DATA_PATH")
    candidate_limit: int = Field(default=15, alias="CANDIDATE_LIMIT", ge=1, le=100)
    default_top_k: int = Field(default=5, alias="DEFAULT_TOP_K", ge=1, le=10)

    @field_validator("data_path", mode="before")
    @classmethod
    def resolve_data_path(cls, value: str | Path | None) -> Path:
        if value is None or value == "":
            return DEFAULT_DATA_PATH
        path = Path(value)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path.resolve()

    @property
    def has_llm_credentials(self) -> bool:
        return bool(self.llm_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
