"""Database package exports."""

from backend.database.db import (
    Database,
    close_database,
    get_database,
    init_database,
    seed_demo_data_if_empty,
)

__all__ = [
    "Database",
    "close_database",
    "get_database",
    "init_database",
    "seed_demo_data_if_empty",
]
