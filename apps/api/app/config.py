"""Settings read from environment variables (prefix RISE20_)."""

import os
from functools import lru_cache

from pydantic import Field, PostgresDsn, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Development-only key. Production refuses to start with it (see the validator below).
DEV_CONTACT_KEY = "ZGV2LW9ubHktY29udGFjdC1rZXktMzItYnl0ZXMhISE="


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RISE20_", env_file=("../../.env", ".env"), extra="ignore"
    )

    environment: str = Field(default="development", pattern="^(development|test|production)$")
    database_url: PostgresDsn = PostgresDsn(
        "postgresql+psycopg://rise20_app:rise20_app@127.0.0.1:5432/rise20"
    )
    migration_database_url: PostgresDsn | None = None
    """Schema owner's connection, used only by Alembic."""
    public_origin: str = "https://localhost"
    """The one origin users load the site from; used for links in emails and Origin checks."""

    contact_encryption_key: str = DEV_CONTACT_KEY
    """Base64 of 32 random bytes. Encrypts phone and WhatsApp numbers at rest."""
    session_days: int = 30
    verification_hours: int = 24
    reset_minutes: int = 30
    invitation_hours: int = 6
    demo_mode: bool = False
    """Test servers only: shows the fictional demo accounts on the sign-in page and lets visitors
    sign in to them with one tap. Never enable where real members exist."""
    trusted_proxies: list[str] = ["127.0.0.1", "::1"]
    """Peers allowed to set X-Forwarded-For (Caddy). Requests from anyone else use their own address."""

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_starttls: bool = False
    mail_from: str = "RISE 20 <no-reply@rise20.example>"

    @model_validator(mode="after")
    def _production_needs_real_secrets(self) -> Settings:
        if self.environment == "production" and self.contact_encryption_key == DEV_CONTACT_KEY:
            raise ValueError("Set RISE20_CONTACT_ENCRYPTION_KEY in production")
        if self.environment == "production" and "RISE20_TRUSTED_PROXIES" not in os.environ:
            # Behind Caddy every request comes from the proxy, so per-client rate limits only
            # work if its exact address is configured for this deployment.
            raise ValueError(
                "Set RISE20_TRUSTED_PROXIES to the reverse proxy's address in production"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
