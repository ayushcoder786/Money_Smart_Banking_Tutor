"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings for the authentication service."""

    app_name: str
    jwt_secret_key: str
    jwt_algorithm: str
    access_token_expire_minutes: int
    mongodb_uri: str
    mongodb_db_name: str
    cors_origins: tuple[str, ...]


def _parse_cors_origins(raw_origins: str) -> tuple[str, ...]:
    origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    return tuple(origins)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings constructed from environment variables."""
    secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if not secret:
        secret = "dev-only-money-smart-banking-tutor-secret-key-change-me"

    cors_raw = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
    )

    return Settings(
        app_name="Money-Smart Banking Tutor API",
        jwt_secret_key=secret,
        jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256").strip() or "HS256",
        access_token_expire_minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")),
        mongodb_uri=os.getenv("MONGODB_URI", "").strip(),
        mongodb_db_name=os.getenv("MONGODB_DB_NAME", "banking_tutor").strip() or "banking_tutor",
        cors_origins=_parse_cors_origins(cors_raw),
    )
