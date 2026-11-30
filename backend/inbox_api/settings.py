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

    # The agent's model (decisión 0007). Any OpenAI-compatible API works; the
    # default is Gemini's. Models are tried in order: a 503 moves on to the next.
    llm_api_key: str | None = Field(
        default=None, validation_alias=AliasChoices("LLM_API_KEY", "GEMINI_API_KEY")
    )
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    # Pinned versions, not "-latest" aliases: an alias can point at the same model
    # as the next entry, which shares its rate limits and defeats the fallback.
    llm_models: list[str] = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]
    embedding_model: str = "gemini-embedding-001"

    # Chat limits (decisión 0012). Configurable so they can follow abuse or quotas.
    widget_threads_per_ip_per_hour: int = 10
    widget_threads_per_tenant_per_day: int = 200
    widget_messages_per_thread_per_hour: int = 30
    widget_messages_per_ip_per_hour: int = 60

    # Agent runs per day (decisiones 0002 and 0012). AGENT_RUNS_PER_DAY is the
    # cap for the whole app: it bounds what a paid model key can spend.
    agent_runs_per_day: int = 300
    agent_runs_per_tenant_per_day: int = 100
    agent_runs_per_demo_per_day: int = 20

    # Billing in Stripe's test mode. Without a key, plans are simply not offered.
    stripe_secret_key: str | None = None
    stripe_webhook_secret: str | None = None
    agent_runs_per_pro_per_day: int = 500

    # The public demo (decisión 0012).
    demo_lifetime_hours: int = 24
    demo_max_live: int = 50
    demo_per_ip_per_hour: int = 5

    # A scripted model instead of a real one: end-to-end tests and local
    # development without a key. Never in production.
    llm_fake: bool = False

    @property
    def agent_configured(self) -> bool:
        return bool(self.llm_api_key) or self.llm_fake

    @field_validator("app_url")
    @classmethod
    def without_trailing_slash(cls, value: str) -> str:
        """Links are built as f"{app_url}/app/...": a trailing slash would double it."""
        return value.rstrip("/")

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
