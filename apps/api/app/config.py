"""Settings read from environment variables (prefix RISE20_)."""

from functools import lru_cache

from pydantic import Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RISE20_", env_file=("../../.env", ".env"), extra="ignore"
    )

    environment: str = Field(default="development", pattern="^(development|test|production)$")
    database_url: PostgresDsn = PostgresDsn(
        "postgresql+psycopg://rise20_app:rise20_app@localhost:5432/rise20"
    )
    migration_database_url: PostgresDsn | None = None
    """Schema owner's connection, used only by Alembic."""
    public_origin: str = "https://localhost"
    """The one origin users load the site from; used for links in emails and Origin checks."""


@lru_cache
def get_settings() -> Settings:
    return Settings()
