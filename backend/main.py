"""FastAPI application entry point for Money-Smart Banking Tutor (Auth & RBAC Phase)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import PyMongoError

from controller.admin_controller import router as admin_router
from controller.auth_controller import require_roles, router as auth_router
from controller.gemini_controller import router as gemini_router
from controller.ollama_controller import router as ollama_router
from controller.rag_controller import router as rag_router
from controller.transformer_controller import router as transformer_router
from controller.user_controller import router as user_router
from core.ai_client import get_ai_config_summary, probe_ollama_status
from core.config import get_settings
from database.mongodb import close_db, init_db, ping_db


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Verify MongoDB Atlas connectivity and ensure indexes before serving."""
    init_db()
    try:
        yield
    finally:
        close_db()


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description=(
            "Authentication and Role-Based Access Control service for Money-Smart Banking Tutor — "
            "Explaining Statements, Loans and UPI Safety Through Voice and Document Images."
        ),
        version="0.2.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    app.include_router(auth_router)
    app.include_router(user_router)
    app.include_router(admin_router)
    app.include_router(gemini_router)
    app.include_router(rag_router)
    app.include_router(ollama_router)
    app.include_router(transformer_router)

    @app.get("/api/health", tags=["System"])
    def health_check() -> dict[str, Any]:
        db_status = "connected"
        try:
            ping_db()
        except (PyMongoError, RuntimeError):
            db_status = "unreachable"

        return {
            "status": "ok",
            "service": "money-smart-banking-tutor-auth",
            "database": db_status,
            "db_name": settings.mongodb_dbname,
            "ai": get_ai_config_summary(),
        }

    @app.get("/api/system/ai-status", tags=["System"])
    def ai_status(_: dict[str, Any] = Depends(require_roles("admin"))) -> dict[str, Any]:
        """Return Admin-only AI provider & database diagnostics without leaking secrets."""
        summary = get_ai_config_summary()
        summary["ollama"] = probe_ollama_status()
        summary["database"] = {
            "db_name": settings.mongodb_dbname,
            "connected": ping_db(),
        }
        return summary

    return app


app = create_app()
