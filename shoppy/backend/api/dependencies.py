"""FastAPI dependency injection."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from backend.database.db import (
    Database,
    close_database,
    get_database,
    init_database,
)


# Database dependency
async def get_db() -> Database:
    """Get database instance for dependency injection."""
    return get_database()


@asynccontextmanager
async def lifespan(app) -> AsyncGenerator[None, None]:
    """Application lifespan manager."""
    # Startup
    logger.info("Starting up...")
    try:
        await init_database()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down...")
    try:
        await close_database()
        logger.info("Database closed")
    except Exception as e:
        logger.error(f"Error closing database: {e}")


# Import here to avoid circular imports
import logging

logger = logging.getLogger(__name__)