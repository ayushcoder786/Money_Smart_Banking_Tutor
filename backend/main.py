"""FastAPI application entry point for Money-Smart Banking Tutor (Auth Phase)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import PyMongoError

from controller.auth_controller import router as auth_router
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
            "Authentication service for Money-Smart Banking Tutor — "
            "Explaining Statements, Loans and UPI Safety Through Voice and Document Images."
        ),
        version="0.1.0",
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

    @app.get("/api/health", tags=["System"])
    def health_check() -> dict[str, str]:
        db_status = "connected"
        try:
            ping_db()
        except (PyMongoError, RuntimeError):
            db_status = "unreachable"

        return {
            "status": "ok",
            "service": "money-smart-banking-tutor-auth",
            "database": db_status,
            "db_name": settings.mongodb_db_name,
        }

    return app


app = create_app()
