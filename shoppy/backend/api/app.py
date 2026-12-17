"""FastAPI application factory and lifecycle."""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.api.errors import register_error_handlers
from backend.config import settings
from backend.database.db import close_database, init_database

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Own the global database lifecycle for the application."""
    logger.info("Starting Shoppy API")
    await init_database()
    try:
        yield
    finally:
        logger.info("Shutting down Shoppy API")
        await close_database()


def create_app() -> FastAPI:
    """Create and configure the Shoppy API."""
    app = FastAPI(
        title="Shoppy API",
        description="Voice-first AI retail management assistant for small grocery and retail shopkeepers",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )
    register_error_handlers(app)

    from backend.api.routers import (
        analytics,
        chat,
        health,
        inventory,
        reminders,
        transactions,
    )

    app.include_router(health.router, prefix="/api", tags=["health"])
    app.include_router(chat.router, prefix="/api", tags=["chat"])
    app.include_router(inventory.router, prefix="/api", tags=["inventory"])
    app.include_router(transactions.router, prefix="/api", tags=["transactions"])
    app.include_router(analytics.router, prefix="/api", tags=["analytics"])
    app.include_router(reminders.router, prefix="/api", tags=["reminders"])

    # Serve assets explicitly, then use the root mount for the HTML application.
    # Mount the root last so it cannot shadow API or /static routes.
    static_dir = Path(__file__).resolve().parent.parent / "static"
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")
    return app


app = create_app()
