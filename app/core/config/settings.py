from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    app_name: str = "family-ai-partner"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_version: str = "0.2.0-phase2r"

    # Human authentication. Browser sessions are opaque, server-side and stored
    # only as token hashes. Signed JWT remains available for explicit API clients.
    auth_jwt_secret: str = ""
    auth_jwt_issuer: str = "family-ai-partner-auth"
    auth_jwt_audience: str = "family-ai-partner"
    auth_bootstrap_token: str = ""
    auth_cookie_name: str = "famai_session"
    auth_cookie_secure: bool = False
    auth_session_ttl_hours: int = 24
    auth_enrollment_ttl_minutes: int = 15
    auth_max_failed_attempts: int = 5
    auth_lockout_minutes: int = 15
    allow_legacy_actor_header: bool = False
    # Local single-owner desktop mode: the loopback-only FamAI app resolves the
    # sole owner automatically. Secure multi-user/session mode remains available
    # by setting this to false.
    local_owner_mode: bool = False

    # Human step-up confirmation for governed actions.
    action_confirmation_ttl_seconds: int = 90

    # Internal control-plane and Core -> Device Agent trust.
    internal_api_key: str = ""
    device_signing_secret: str = ""
    device_signature_ttl_seconds: int = 60

    validator_signing_secret: str = ""
    test_runner_signing_secret: str = ""
    deployment_signing_secret: str = ""

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "family_ai"
    postgres_user: str = "family_ai_app"
    postgres_password: str = ""

    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_stream: str = "family-ai-events"
    redis_group: str = "family-ai-workers"

    outbox_poll_seconds: float = 0.5
    scheduler_interval_seconds: float = 5.0
    idempotency_ttl_hours: int = 24

    otel_enabled: bool = True
    otel_exporter_otlp_endpoint: str = ""

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/0"


@lru_cache
def get_settings() -> Settings:
    return Settings()
