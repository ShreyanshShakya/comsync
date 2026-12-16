"""FastAPI dependency injection."""

from backend.database.db import Database, get_database


async def get_db() -> Database:
    """Return the application's shared database instance."""
    return get_database()
