"""Configuration: env and settings. No hardcoded secrets or paths."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# .env in project root (parent of src/) so it loads regardless of cwd
_ENV_PATH = Path(__file__).resolve().parent.parent.parent / ".env"


class LLMProviderConfig(BaseSettings):
    """Single LLM provider (Mistral)."""

    model_config = SettingsConfigDict(env_prefix="", extra="ignore")

    api_key: str = Field(default="", description="API key for the provider")
    base_url: Optional[str] = Field(default=None, description="OpenAI-compatible base URL")
    model: str = Field(default="mistral-small-latest", description="Model name")


class Settings(BaseSettings):
    """Application settings from environment. No hardcoded defaults for secrets."""

    model_config = SettingsConfigDict(
        env_file=str(_ENV_PATH) if _ENV_PATH.exists() else ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    mistral_api_key: str = Field(default="", alias="MISTRAL_API_KEY")
    mistral_base_url: str = Field(default="https://api.mistral.ai/v1", alias="MISTRAL_BASE_URL")
    mistral_model: str = Field(default="mistral-small-latest", alias="MISTRAL_MODEL")

    interview_log_path: Path = Field(
        default=Path("interview_log.json"),
        description="Path to save session log JSON",
    )
    agents_thoughts_path: Path = Field(
        default=Path("interview_agents_thoughts.json"),
        alias="INTERVIEW_AGENTS_THOUGHTS_PATH",
        description="Path to save sub-agents thoughts JSON",
    )
    termination_phrase: str = Field(
        default="Стоп интервью,Стоп игра",
        alias="TERMINATION_PHRASE",
        description="Comma-separated phrases to trigger final feedback",
    )
    interview_max_turns: int = Field(
        default=50,
        ge=1,
        le=200,
        alias="INTERVIEW_MAX_TURNS",
        description="Max dialogue turns per session (candidate-agent mode and safety limit)",
    )
    default_participant_name: str = Field(
        default="Candidate",
        alias="DEFAULT_PARTICIPANT_NAME",
        description="Default participant name when not set by args/env (interactive mode)",
    )
    default_position: str = Field(
        default="Backend Developer",
        alias="DEFAULT_POSITION",
        description="Default position when not set by args/env (interactive mode)",
    )
    default_grade: str = Field(
        default="Junior",
        alias="DEFAULT_GRADE",
        description="Default grade when not set by args/env (interactive mode)",
    )
    default_experience: str = Field(
        default="Not specified",
        alias="DEFAULT_EXPERIENCE",
        description="Default experience when not set by args/env (interactive mode)",
    )
    default_min_candidate_exchanges: int = Field(
        default=5,
        ge=1,
        le=100,
        alias="DEFAULT_MIN_CANDIDATE_EXCHANGES",
        description="Default min_candidate_exchanges when not in scenario JSON",
    )

    @field_validator("interview_log_path", "agents_thoughts_path", mode="before")
    @classmethod
    def _path_from_str(cls, v: object) -> Path:
        if isinstance(v, str):
            return Path(v)
        return v  # type: ignore[return-value]

    @field_validator("mistral_api_key", mode="before")
    @classmethod
    def _strip_api_key(cls, v: object) -> str:
        if isinstance(v, str):
            return v.strip()
        return v  # type: ignore[return-value]

    @model_validator(mode="after")
    def _fallback_api_key(self) -> "Settings":
        key = (self.mistral_api_key or "").strip()
        if not key:
            key = (os.environ.get("OPENAI_API_KEY") or "").strip()
        if key:
            object.__setattr__(self, "mistral_api_key", key)
        return self

    def get_primary_llm_config(self) -> dict:
        """Build LLM config dict (OpenAI-compatible). No hardcoded keys."""
        return {
            "model": self.mistral_model,
            "api_key": (self.mistral_api_key or "").strip(),
            "base_url": (self.mistral_base_url or "").strip(),
        }


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance (Dependency Inversion: callers depend on this)."""
    return Settings()
