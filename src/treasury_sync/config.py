from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "TreasurySync API"
    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    # PostgreSQL 16
    database_url: str = "postgresql://treasury:treasury@localhost:5432/treasury_sync"
    db_pool_min_size: int = 2
    db_pool_max_size: int = 10

    # Security
    jwt_secret_key: str = Field(
        default="dev-only-change-me-in-production-32-bytes-minimum",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    erp_webhook_secret: str = Field(
        default="dev-erp-webhook-hmac-secret",
        min_length=16,
    )

    # ERP Integration
    erp_mode: Literal["sandbox", "http"] = "sandbox"
    erp_base_url: str = "https://sandbox-erp.example.com/api/v1"
    erp_api_key: str = "sandbox-api-key"
    erp_timeout_seconds: float = 5.0
    erp_max_retries: int = 3
    erp_backoff_base_seconds: float = 0.25

    # AI Provider
    ai_mode: Literal["mock", "openai"] = "mock"
    ai_api_key: str = ""
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: float = 15.0

    @model_validator(mode="after")
    def _validate_production_secrets(self) -> "Settings":
        if self.app_env == "production":
            if self.jwt_secret_key.startswith("dev-"):
                raise ValueError("JWT_SECRET_KEY must be set to a secure value in production")
            if self.erp_webhook_secret.startswith("dev-"):
                raise ValueError("ERP_WEBHOOK_SECRET must be set to a secure value in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
