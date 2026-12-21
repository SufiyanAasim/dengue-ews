"""Application settings loaded from environment variables and .env."""

from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for database, API, CORS, and timeouts."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/dengue_ews"
    frontend_origin: str = "http://localhost:5173"
    frontend_origin_regex: str | None = None
    log_level: str = "INFO"
    request_timeout_seconds: float = 30.0
    rate_limit_per_minute: int = 600
    # Worker processes for the offline back-test; None means CPU count - 1.
    # Set 1 on small cloud instances to keep memory low.
    backtest_workers: int | None = None

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, v: str) -> str:
        """Accept postgres:// and postgresql:// URLs (as issued by Render) for psycopg 3."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix) :]
        return v

    @property
    def cors_origins(self) -> list[str]:
        """FRONTEND_ORIGIN as a list (comma-separated values allowed, trailing / removed)."""
        return [o.strip().rstrip("/") for o in self.frontend_origin.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
