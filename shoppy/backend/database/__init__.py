"""Database package exports."""

from backend.database.db import (
    Database,
    get_database,
    init_database,
    close_database,
    seed_demo_data_if_empty,
)

__all__ = [
    "Database",
    "get_database",
    "init_database",
    "close_database",
    "seed_demo_data_if_empty",
]