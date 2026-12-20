"""Application settings loaded from environment variables / .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

AppEnv = Literal["local", "aws"]
FaultInjectMode = Literal["NONE", "HOLD_FAIL", "PAYMENT_FAIL", "SHIPPING_FAIL"]

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict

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

except ImportError:
    @dataclass
    class Settings:  # type: ignore[no-redef]
        """Lightweight stdlib fallback for AWS Lambda runtimes without pydantic_settings."""

        app_env: str = os.environ.get("APP_ENV", "aws")
        demo_mode: bool = os.environ.get("DEMO_MODE", "true").lower() in ("true", "1", "yes")
        aws_region: str = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))
        table_prefix: str = os.environ.get("TABLE_PREFIX", "oh-dev-")
        local_db_path: str = os.environ.get("LOCAL_DB_PATH", "/tmp/local_officehub.db")
        redis_url: str = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
        fault_inject: str = os.environ.get("FAULT_INJECT", "NONE")
        backend_host: str = os.environ.get("BACKEND_HOST", "0.0.0.0")
        backend_port: int = int(os.environ.get("BACKEND_PORT", "8000"))
        frontend_origin: str = os.environ.get("FRONTEND_ORIGIN", "http://localhost:3000")
        gemini_api_key: str = os.environ.get("GEMINI_API_KEY", "")
        event_bus_name: str = os.environ.get("EVENT_BUS_NAME", "officehub-events")
        jwt_secret_key: str = os.environ.get("JWT_SECRET_KEY", "officehub-b2b-dev-secret-key-change-in-prod")
        jwt_expire_minutes: int = int(os.environ.get("JWT_EXPIRE_MINUTES", "1440"))
        vietqr_bank_id: str = os.environ.get("VIETQR_BANK_ID", "vietcombank")
        vietqr_account_no: str = os.environ.get("VIETQR_ACCOUNT_NO", "9344566957")
        vietqr_account_name: str = os.environ.get("VIETQR_ACCOUNT_NAME", "TRAN THANH LUON")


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
