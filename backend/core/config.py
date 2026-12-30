"""Application configuration loaded from backend/.env and environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")


def _env(*keys: str, default: str = "") -> str:
    """Return the first non-empty environment variable value among `keys`."""
    for key in keys:
        val = os.getenv(key)
        if val is not None and val.strip():
            return val.strip()
    return default


def _build_cors_origins() -> tuple[str, ...]:
    """Derive allowed CORS origins from `frontend_url` (or fallback `CORS_ORIGINS`)."""
    raw = _env("frontend_url", "CORS_ORIGINS", default="http://localhost:5173")
    origins: list[str] = []

    for item in raw.split(","):
        url = item.strip().rstrip("/")
        if not url:
            continue
        if url not in origins:
            origins.append(url)

        parsed = urlparse(url)
        if parsed.hostname == "localhost" and parsed.port:
            alt = f"{parsed.scheme}://127.0.0.1:{parsed.port}"
            if alt not in origins:
                origins.append(alt)
        elif parsed.hostname == "127.0.0.1" and parsed.port:
            alt = f"{parsed.scheme}://localhost:{parsed.port}"
            if alt not in origins:
                origins.append(alt)

    return tuple(origins)


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings aligned with lowercase .env keys."""

    app_name: str
    mongodb_url: str
    mongodb_dbname: str
    jwt_secret_key: str
    jwt_algorithm: str
    access_token_expire_minutes: int
    admin_invite_code: str
    frontend_url: str
    cors_origins: tuple[str, ...]
    gemini_apikey: str
    gemini_model: str
    gemini_embedding_model: str
    rag_embedding_dim: int
    input_price_per_million: float
    output_price_per_million: float
    context_window: int
    ollama_baseurl: str
    ollama_model: str

    @property
    def is_gemini_configured(self) -> bool:
        """Return True if a non-placeholder Gemini API key is set."""
        key = self.gemini_apikey.strip()
        if not key:
            return False
        if set(key) <= {"-"}:
            return False
        lowered = key.lower()
        return not (lowered.startswith("your-") or lowered.startswith("replace-"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings constructed from environment variables."""
    secret = _env("jwt_secretkey", "JWT_SECRET_KEY")
    if not secret:
        secret = "dev-only-money-smart-banking-tutor-secret-key-change-me"

    frontend_url = _env("frontend_url", default="http://localhost:5173").rstrip("/")

    return Settings(
        app_name="Money-Smart Banking Tutor API",
        mongodb_url=_env("mongodb_url", "MONGODB_URI"),
        mongodb_dbname=_env("mongodb_dbname", "MONGODB_DB_NAME", default="banking_tutor"),
        jwt_secret_key=secret,
        jwt_algorithm=_env("jwt_algorithm", "JWT_ALGORITHM", default="HS256"),
        access_token_expire_minutes=int(
            _env("access_token_expire_minutes", "ACCESS_TOKEN_EXPIRE_MINUTES", default="60")
        ),
        admin_invite_code=_env("admin_invite_code", "ADMIN_INVITE_CODE"),
        frontend_url=frontend_url,
        cors_origins=_build_cors_origins(),
        gemini_apikey=_env("gemini_apikey", "GEMINI_API_KEY"),
        gemini_model=_env("gemini_model", "GEMINI_MODEL", default="gemini-3.5-flash-lite"),
        gemini_embedding_model=_env(
            "gemini_embedding_model",
            "GEMINI_EMBEDDING_MODEL",
            default="gemini-embedding-001",
        ),
        rag_embedding_dim=int(_env("rag_embedding_dim", "RAG_EMBEDDING_DIM", default="768")),
        input_price_per_million=float(
            _env("input_price_per_million", "INPUT_PRICE_PER_MILLION", default="0.50")
        ),
        output_price_per_million=float(
            _env("output_price_per_million", "OUTPUT_PRICE_PER_MILLION", default="1.50")
        ),
        context_window=int(_env("context_window", "CONTEXT_WINDOW", default="1000000")),
        ollama_baseurl=_env("ollama_baseurl", "OLLAMA_BASE_URL", default="http://localhost:11434").rstrip("/"),
        ollama_model=_env("ollama_model", "OLLAMA_MODEL", default="qwen3-vl:2b-instruct"),
    )
