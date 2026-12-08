"""Application settings, read only from environment variables (or a local .env file)."""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Audience used for locally-signed mock Google ID tokens (AUTH_MODE=mock). Not a secret.
MOCK_GOOGLE_AUDIENCE = "problemhub-mock-client"
MOCK_GOOGLE_ISSUER = "https://mock-google.problemhub.local"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Root .env when running from backend/, or backend/.env; real env vars always win.
        env_file=("../.env", ".env"),
        extra="ignore",
    )

    # staging = production hardening (no API docs, HSTS) but mock login allowed: used by the
    # CI DAST stage and local demos without Google credentials. production forbids mock login.
    environment: Literal["development", "test", "staging", "production"] = "development"
    database_url: str

    # ---- Auth ----
    # "google": verify real Google ID tokens (needs GOOGLE_CLIENT_ID).
    # "mock":   verify ID tokens signed locally with MOCK_GOOGLE_SECRET (dev/test only).
    auth_mode: Literal["google", "mock"] = "google"
    google_client_id: str = ""
    mock_google_secret: str = ""
    jwt_secret: str
    jwt_expire_minutes: int = 60

    frontend_origin: str = "http://localhost:3000"

    # ---- AI analysis (Phase 4) ----
    # "anthropic": real Claude API calls (needs ANTHROPIC_API_KEY + AI_MODEL).
    # "groq":      Groq API, free tier (needs GROQ_API_KEY + GROQ_MODEL). No web search.
    # "mock":      deterministic placeholder analysis, no API key / no cost (dev, demos, CI).
    ai_mode: Literal["anthropic", "groq", "mock"] = "mock"
    anthropic_api_key: str = ""
    ai_model: str = "claude-opus-5-5"
    ai_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    ai_timeout_seconds: float = 90.0
    ai_web_search_max_uses: int = 5
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    ai_max_attempts: int = 3  # per problem version (spec: max 3 attempts)

    # ---- Email (Phase 6) ----
    # "console": log only (free, default). "resend": send via Resend (needs RESEND_API_KEY).
    email_mode: Literal["console", "resend"] = "console"
    resend_api_key: str = ""
    email_from: str = "ProblemHub <noreply@example.com>"

    log_level: str = "INFO"
    rate_limit_enabled: bool = True

    @property
    def is_deployed(self) -> bool:
        """True for staging/production: the hardened, reverse-proxied (HTTPS) deployment."""
        return self.environment in ("staging", "production")

    @model_validator(mode="after")
    def _check_security(self) -> "Settings":
        """Fail fast on insecure configuration instead of running with it."""
        if len(self.jwt_secret) < 32 or self.jwt_secret.startswith("change_me"):
            raise ValueError("JWT_SECRET must be a random string of at least 32 characters")
        if not 5 <= self.jwt_expire_minutes <= 24 * 60:
            raise ValueError("JWT_EXPIRE_MINUTES must be between 5 and 1440")
        if self.auth_mode == "mock":
            if self.environment == "production":
                raise ValueError("AUTH_MODE=mock is not allowed when ENVIRONMENT=production")
            if len(self.mock_google_secret) < 32:
                raise ValueError("AUTH_MODE=mock requires MOCK_GOOGLE_SECRET (>= 32 chars)")
        if self.auth_mode == "google" and not self.google_client_id:
            raise ValueError("AUTH_MODE=google requires GOOGLE_CLIENT_ID")
        if self.ai_mode == "anthropic":
            if not self.anthropic_api_key or self.anthropic_api_key.startswith("your-"):
                raise ValueError("AI_MODE=anthropic requires ANTHROPIC_API_KEY")
            if not self.ai_model.startswith("claude-"):
                raise ValueError("AI_MODEL must be a Claude model id, e.g. claude-opus-5-5")
        if self.ai_mode == "groq":
            if not self.groq_api_key or self.groq_api_key.startswith("your-"):
                raise ValueError("AI_MODE=groq requires GROQ_API_KEY")
            if not self.groq_model.strip():
                raise ValueError("AI_MODE=groq requires GROQ_MODEL, e.g. openai/gpt-oss-120b")
        if self.email_mode == "resend" and (
            not self.resend_api_key or self.resend_api_key.startswith("your-")
        ):
            raise ValueError("EMAIL_MODE=resend requires RESEND_API_KEY")
        if not 10 <= self.ai_timeout_seconds <= 600:
            raise ValueError("AI_TIMEOUT_SECONDS must be between 10 and 600")
        if not 0 <= self.ai_web_search_max_uses <= 10:
            raise ValueError("AI_WEB_SEARCH_MAX_USES must be between 0 and 10")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from env


settings = get_settings()
