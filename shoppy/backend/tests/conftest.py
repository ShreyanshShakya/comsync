"""Shared test configuration and fixtures."""

import pytest
import pytest_asyncio
import tempfile
from pathlib import Path

from backend.config import settings
from backend.database.db import Database, close_database, set_database
from backend.database.seed import seed_demo_data


@pytest_asyncio.fixture
async def temp_db():
    """Create a temporary database for testing."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = Path(f.name)

    original_path = settings.database_path
    settings.database_path = db_path

    await close_database()

    db = Database(db_path)
    await db.connect()
    await db.init_schema()  # Use the proper init_schema method

    # Set as global database for services
    set_database(db)

    yield db

    # Cleanup
    await db.close()
    await close_database()
    settings.database_path = original_path
    if db_path.exists():
        db_path.unlink()


@pytest_asyncio.fixture
async def seeded_db(temp_db):
    """Database with demo data seeded."""
    await seed_demo_data()
    return temp_db


@pytest_asyncio.fixture
async def async_seeded_db(temp_db):
    """Database with demo data seeded for async tests."""
    await seed_demo_data()
    return temp_db