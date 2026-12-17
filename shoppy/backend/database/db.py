"""Database connection and session management."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite

from backend.config import settings


class Database:
    """Async SQLite database manager."""

    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or settings.database_path
        self._pool: aiosqlite.Connection | None = None
        self._transaction_lock = asyncio.Lock()

    async def connect(self) -> None:
        """Initialize database connection and enable WAL mode."""
        # Ensure parent directory exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._pool = await aiosqlite.connect(
            self.db_path,
            timeout=30.0,
            isolation_level=None,  # Autocommit mode for explicit transactions
        )
        # Enable row factory for named column access
        self._pool.row_factory = aiosqlite.Row
        # Enable WAL mode for better concurrency
        await self._pool.execute("PRAGMA journal_mode = WAL;")
        # Enable foreign keys
        await self._pool.execute("PRAGMA foreign_keys = ON;")
        # Set busy timeout
        await self._pool.execute("PRAGMA busy_timeout = 5000;")

    async def close(self) -> None:
        """Close database connection."""
        if self._pool:
            await self._pool.close()
            self._pool = None

    @asynccontextmanager
    async def transaction(self) -> AsyncGenerator[aiosqlite.Connection, None]:
        """Provide a serialized transaction context on this connection."""
        async with self._transaction_lock:
            if not self._pool:
                await self.connect()

            try:
                await self._pool.execute("BEGIN IMMEDIATE")
                yield self._pool
                await self._pool.execute("COMMIT")
            except BaseException:
                # Also roll back on cancellation so a cancelled request cannot
                # leave the shared connection inside an open transaction.
                if self._pool is not None and self._pool.in_transaction:
                    await self._pool.execute("ROLLBACK")
                raise

    async def execute(self, query: str, params: tuple = ()) -> aiosqlite.Cursor:
        """Execute a single query outside an explicit transaction."""
        async with self._transaction_lock:
            if not self._pool:
                await self.connect()
            return await self._pool.execute(query, params)

    async def executemany(self, query: str, params_list: list[tuple]) -> None:
        """Execute multiple queries outside an explicit transaction."""
        async with self._transaction_lock:
            if not self._pool:
                await self.connect()
            await self._pool.executemany(query, params_list)

    async def fetchone(self, query: str, params: tuple = ()) -> aiosqlite.Row | None:
        """Fetch a single row outside an explicit transaction."""
        async with self._transaction_lock:
            if not self._pool:
                await self.connect()
            async with self._pool.execute(query, params) as cursor:
                return await cursor.fetchone()

    async def fetchall(self, query: str, params: tuple = ()) -> list[aiosqlite.Row]:
        """Fetch all rows outside an explicit transaction."""
        async with self._transaction_lock:
            if not self._pool:
                await self.connect()
            async with self._pool.execute(query, params) as cursor:
                return await cursor.fetchall()

    async def init_schema(self) -> None:
        """Initialize database schema using executescript."""
        await self.connect()

        # Read and execute schema
        schema_path = Path(__file__).parent / "schema.sql"
        schema_sql = schema_path.read_text(encoding="utf-8")

        # Use executescript to handle multiple statements including triggers.
        await self._pool.executescript(schema_sql)

        # Migrate existing databases without affecting previously recorded sales.
        async with self._pool.execute("PRAGMA table_info(transactions)") as cursor:
            columns = {row["name"] for row in await cursor.fetchall()}
        if "request_id" not in columns:
            await self._pool.execute(
                "ALTER TABLE transactions ADD COLUMN request_id TEXT"
            )
        if "request_fingerprint" not in columns:
            await self._pool.execute(
                "ALTER TABLE transactions ADD COLUMN request_fingerprint TEXT"
            )
        await self._pool.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_transactions_request_id
            ON transactions(request_id) WHERE request_id IS NOT NULL
            """
        )


# Global database instance
_db: Database | None = None


def get_database() -> Database:
    """Get the global database instance."""
    global _db
    if _db is None:
        _db = Database()
    return _db


def set_database(db: Database) -> None:
    """Set the global database instance (for testing)."""
    global _db
    _db = db


async def init_database() -> None:
    """Initialize database schema."""
    db = get_database()
    await db.init_schema()

    # Seed demo data if enabled and database is empty
    if settings.seed_demo_on_empty:
        await seed_demo_data_if_empty()


async def seed_demo_data_if_empty() -> None:
    """Seed demo data only if products table is empty."""
    db = get_database()
    count = await db.fetchone("SELECT COUNT(*) as cnt FROM products")
    if count and count["cnt"] == 0:
        from backend.database.seed import seed_demo_data

        await seed_demo_data()


async def close_database() -> None:
    """Close database connection."""
    global _db
    if _db:
        await _db.close()
        _db = None
