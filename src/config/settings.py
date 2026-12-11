"""
Camrity — Application Settings
Loads configuration from the .env file via pydantic-settings.
Never hardcode secrets here — all values come from environment variables.
"""

from functools import lru_cache
from typing import Literal, Optional

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url


class Settings(BaseSettings):
    """Centralised settings object parsed once at startup.

    All fields map directly to keys in .env / .env.example.
    Optional fields default to None so the app can start without every
    provider configured — the LLM client validates the required keys at
    construction time.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        # Extra fields in .env are silently ignored so adding new vars
        # to .env doesn't break a running instance.
        extra="ignore",
    )

    # ------------------------------------------------------------------ #
    # LLM Provider selection
    # ------------------------------------------------------------------ #
    LLM_PROVIDER: str = "groq"

    # Groq (free tier — recommended for students)
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "llama-3.1-8b-instant"

    # Google Gemini (free tier)
    GEMINI_API_KEY: Optional[str] = None
    GOOGLE_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-1.5-flash"

    # OpenAI (paid)
    OPENAI_API_KEY: Optional[str] = None

    # Anthropic (paid)
    ANTHROPIC_API_KEY: Optional[str] = None

    # Ollama (fully local — no key needed)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3"

    # ------------------------------------------------------------------ #
    # Database
    # ------------------------------------------------------------------ #
    DATABASE_URL: str = (
        "postgresql+psycopg2://postgres:password@localhost:5432/ai_jobs_automation"
    )

    # ------------------------------------------------------------------ #
    # Web Search
    # ------------------------------------------------------------------ #
    TAVILY_API_KEY: Optional[str] = None

    # ------------------------------------------------------------------ #
    # Email Delivery
    # ------------------------------------------------------------------ #
    EMAIL_PROVIDER: str = "sendgrid"
    SENDGRID_API_KEY: Optional[str] = None
    RESEND_API_KEY: Optional[str] = None
    FROM_EMAIL: str = "applications@example.com"

    # ------------------------------------------------------------------ #
    # File Storage
    # ------------------------------------------------------------------ #
    STORAGE_BACKEND: str = "local"
    LOCAL_STORAGE_PATH: str = "./data"

    # ------------------------------------------------------------------ #
    # Embeddings & Vector Search
    # ------------------------------------------------------------------ #
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    # ------------------------------------------------------------------ #
    # Application Config
    # ------------------------------------------------------------------ #
    APP_ENV: str = "development"
    DEBUG: bool = False
    SECRET_KEY: Optional[str] = None
    AUTH_MODE: Literal["local", "google"] = "local"
    GOOGLE_WEB_CLIENT_ID: Optional[str] = None
    GOOGLE_WEB_CLIENT_SECRET: Optional[str] = None
    GOOGLE_TOKEN_KEY: Optional[str] = None
    GOOGLE_CALLBACK_URL: str = "http://localhost:8000/auth/google/callback"
    FRONTEND_ORIGIN: str = "http://localhost:3000"
    YOUTUBE_API_KEY: Optional[str] = None
    ALLOWED_ORIGINS: str = "http://localhost:3000"
    SPAM_FILTER_THRESHOLD: float = 0.7

    @model_validator(mode="after")
    def hosted_identity(self):
        if self.APP_ENV.lower() in {"prod", "production"}:
            if self.AUTH_MODE != "google":
                raise ValueError("Production requires AUTH_MODE=google.")
            if not all(
                url.startswith("https://")
                for url in (self.FRONTEND_ORIGIN, self.GOOGLE_CALLBACK_URL)
            ):
                raise ValueError(
                    "Production requires HTTPS frontend and callback URLs."
                )
        return self

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug(cls, value: object) -> object:
        """Handle deployment-style DEBUG values such as DEBUG=release."""
        if isinstance(value, str) and value.strip().lower() in {"release", "prod"}:
            return False
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached Settings singleton.

    Using @lru_cache means the .env file is read exactly once per process,
    which is both efficient and makes it easy to override in tests by
    clearing the cache: get_settings.cache_clear().
    """
    return Settings()


def get_database_url() -> URL:
    """Keep existing PostgreSQL URLs on the installed synchronous driver."""
    url = make_url(get_settings().DATABASE_URL)
    if url.drivername in {"postgres", "postgresql"}:
        return url.set(drivername="postgresql+psycopg2")
    return url
