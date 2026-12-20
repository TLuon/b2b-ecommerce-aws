"""Application settings loaded from environment variables / .env."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["local", "aws"]
FaultInjectMode = Literal["NONE", "HOLD_FAIL", "PAYMENT_FAIL", "SHIPPING_FAIL"]


class Settings(BaseSettings):
    """Unified configuration for Local Runner and AWS Lambda runtimes."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: AppEnv = "local"
    demo_mode: bool = True
    aws_region: str = "ap-southeast-1"
    table_prefix: str = "oh-dev-"
    local_db_path: str = "backend/database/local_officehub.db"
    redis_url: str = "redis://localhost:6379/0"
    fault_inject: FaultInjectMode = "NONE"
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    frontend_origin: str = "http://localhost:3000"
    gemini_api_key: str = ""
    event_bus_name: str = "officehub-events"
    jwt_secret_key: str = "officehub-b2b-dev-secret-key-change-in-prod"
    jwt_expire_minutes: int = 1440
    vietqr_bank_id: str = "vietcombank"
    vietqr_account_no: str = "9344566957"
    vietqr_account_name: str = "TRAN THANH LUON"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()


def reset_settings_cache() -> None:
    """Clear cached settings (useful in unit tests when env vars change)."""
    get_settings.cache_clear()


def full_table_name(base_name: str) -> str:
    """Resolve physical DynamoDB table name with configured prefix."""
    prefix = get_settings().table_prefix
    if base_name.startswith(prefix):
        return base_name
    return f"{prefix}{base_name}"
