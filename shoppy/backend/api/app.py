"""FastAPI application factory."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.errors import register_error_handlers


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    
    @asynccontextmanager
    async def app_lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        # Startup
        logger.info("Starting Shoppy API...")
        try:
            await init_database()
            logger.info("Database initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise
        
        yield
        
        # Shutdown
        logger.info("Shutting down Shoppy API...")
        try:
            await close_database()
            logger.info("Database closed")
        except Exception as e:
            logger.error(f"Error closing database: {e}")
    
    app = FastAPI(
        title="Shoppy API",
        description="Voice-first AI retail management assistant for small grocery and retail shopkeepers",
        version="1.0.0",
        lifespan=app_lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Register error handlers
    register_error_handlers(app)
    
    # Include routers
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
    
    return app


# Import here to avoid circular imports
import logging

from backend.database.db import close_database, init_database

logger = logging.getLogger(__name__)


# Create the app instance
app = create_app()