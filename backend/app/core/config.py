"""Application configuration loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_ENV: str = "local"
    APP_NAME: str = "SkillBridge"
    FRONTEND_URL: str = "http://localhost:3000"
    BACKEND_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:3000"

    DATABASE_URL: str = "postgresql+psycopg://skillbridge:skillbridge_dev_password@localhost:5432/skillbridge"
    REDIS_URL: str = "redis://localhost:6379/0"

    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_TLS: bool = False
    SMTP_SSL: bool = False
    EMAIL_FROM: str = "SkillBridge <no-reply@skillbridge.local>"
    EMAIL_MAX_RETRIES: int = 5

    STORAGE_BACKEND: str = "local"
    UPLOAD_DIR: str = "../data"  # private file root: uploads/, resumes/, organization_documents/, opportunity_images/
    MAX_UPLOAD_MB: int = 10
    MAX_IMAGE_MB: int = 5

    EMBEDDING_MODEL: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    EMBEDDING_DIM: int = 384
    MODEL_CACHE_DIR: str = "../ai_models"
    EMBEDDINGS_ENABLED: bool = True
    SEMANTIC_SIMILARITY_THRESHOLD: float = 0.72
    MATCHING_MIN_SCORE: int = 40

    LLM_PROVIDER: str = "none"  # none | openai_compatible
    LLM_BASE_URL: str = ""
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""

    SESSION_SECRET: str = Field(default="dev-only-insecure-secret-change-me", alias="JWT_SECRET_OR_SESSION_SECRET")
    SESSION_COOKIE_NAME: str = "sb_session"
    CSRF_COOKIE_NAME: str = "sb_csrf"
    SESSION_IDLE_MINUTES: int = 60 * 24
    SESSION_ABSOLUTE_HOURS: int = 24 * 14
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    EMAIL_TOKEN_HOURS: int = 48
    RESET_TOKEN_MINUTES: int = 60
    OTP_MINUTES: int = 10  # registration email code lifetime
    OTP_MAX_ATTEMPTS: int = 5  # wrong guesses before the code is void
    OTP_RESEND_SECONDS: int = 60  # minimum wait between codes to the same address

    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_LOGIN_PER_15MIN: int = 10
    RATE_LIMIT_SENSITIVE_PER_HOUR: int = 20

    TASKS_EAGER: bool = False  # run background jobs inline (tests / no worker)

    BOOTSTRAP_ADMIN_EMAIL: str = ""
    BOOTSTRAP_ADMIN_PASSWORD: str = ""
    BOOTSTRAP_ADMIN_NAME: str = "Platform Administrator"

    @field_validator("COOKIE_SAMESITE")
    @classmethod
    def _samesite(cls, v: str) -> str:
        v = v.lower()
        if v not in {"lax", "strict", "none"}:
            raise ValueError("COOKIE_SAMESITE must be lax, strict or none")
        return v

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() in {"production", "prod"}

    @property
    def upload_path(self) -> Path:
        return Path(self.UPLOAD_DIR).resolve()

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.is_production:
        if "dev-only" in s.SESSION_SECRET or "REPLACE" in s.SESSION_SECRET or len(s.SESSION_SECRET) < 32:
            raise RuntimeError("A strong SESSION secret is required in production")
        s.COOKIE_SECURE = True
    return s


settings = get_settings()
