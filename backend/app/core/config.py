"""Configuration centrale, chargée depuis les variables d'environnement (et le fichier .env)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_JWT_SECRET = "dev-secret-change-me-before-production"
_DEV_INTERNAL_SECRET = "dev-internal-secret"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "CoachAI API"
    APP_ENV: Literal["development", "test", "production"] = "development"
    LOG_LEVEL: str = "INFO"
    API_PREFIX: str = "/api/v1"

    MONGODB_URI: str = "mongodb://127.0.0.1:27017/?directConnection=true"
    MONGODB_DB: str = "kinetic"
    MONGODB_TIMEOUT_MS: int = 10_000

    JWT_SECRET: str = Field(default=_DEV_JWT_SECRET, min_length=32)
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TTL_MINUTES: int = 60
    JWT_REFRESH_TTL_DAYS: int = 30

    INTERNAL_API_SECRET: str = Field(default=_DEV_INTERNAL_SECRET, min_length=16)

    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    SMTP_HOST: str = "sandbox.smtp.mailtrap.io"
    SMTP_PORT: int = 2525
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "KINETIC <noreply@kinetic-fitness.com>"

    WGER_API_URL: str = "https://wger.de/api/v2"
    WGER_TIMEOUT_SECONDS: float = 8.0
    WGER_FOOD_TIMEOUT_SECONDS: float = 20.0
    WGER_CONCURRENCY: int = 25

    @property
    def smtp_configured(self) -> bool:
        return bool(self.SMTP_USER and self.SMTP_PASSWORD)

    @model_validator(mode="after")
    def _refuse_default_secrets_in_production(self) -> "Settings":
        if self.APP_ENV == "production" and (
            self.JWT_SECRET == _DEV_JWT_SECRET or self.INTERNAL_API_SECRET == _DEV_INTERNAL_SECRET
        ):
            raise ValueError("JWT_SECRET et INTERNAL_API_SECRET doivent être définis en production.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
