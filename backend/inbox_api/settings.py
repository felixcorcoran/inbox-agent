from functools import lru_cache

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration read from environment variables (and `.env` in local development)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(description="Postgres URL, as Neon gives it")
    environment: str = "development"

    # Public address of the web app, for links in emails. Better Auth's own
    # setting is reused so it is configured once.
    app_url: str = Field(
        default="http://localhost:3000",
        validation_alias=AliasChoices("APP_URL", "BETTER_AUTH_URL"),
    )

    # Emails go through Resend; without a key they are logged instead.
    resend_api_key: str | None = None
    email_from: str = "inbox-agent <onboarding@resend.dev>"

    # Bearer token for /internal endpoints (the scheduled job drain). Unset:
    # those endpoints answer 404.
    internal_token: str | None = None

    # Key for hashing client IPs in rate limits, so raw IPs are never stored.
    # Falls back to BETTER_AUTH_SECRET, which every deployment already has.
    ip_hash_secret: str = Field(
        default="dev-only-not-secret",
        validation_alias=AliasChoices("IP_HASH_SECRET", "BETTER_AUTH_SECRET"),
    )

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        """Neon and most tools hand out `postgres://` or `postgresql://` URLs.

        SQLAlchemy needs the driver in the scheme, so it is added here once
        instead of asking every environment to remember it.
        """
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
