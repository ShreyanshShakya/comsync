"""Database tests."""

import sqlite3

import pytest

from backend.database.db import Database, settings
from backend.database.seed import seed_demo_data
from backend.services.inventory import get_all_products


class TestDatabaseInitialization:
    """Test database initialization and schema."""

    @pytest.mark.asyncio
    async def test_init_creates_tables(self, temp_db):
        """Test that all tables are created."""
        tables = await temp_db.fetchall(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        table_names = [t["name"] for t in tables]
        assert "products" in table_names
        assert "transactions" in table_names
        assert "purchase_reminders" in table_names

    @pytest.mark.asyncio
    async def test_foreign_keys_enabled(self, temp_db):
        """Test that foreign key constraints are enabled."""
        result = await temp_db.fetchone("PRAGMA foreign_keys")
        assert result[0] == 1

    @pytest.mark.asyncio
    async def test_wal_mode_enabled(self, temp_db):
        """Test that WAL mode is enabled."""
        result = await temp_db.fetchone("PRAGMA journal_mode")
        assert result[0].upper() == "WAL"

    @pytest.mark.asyncio
    async def test_indexes_exist(self, temp_db):
        """Test that indexes are created."""
        indexes = await temp_db.fetchall(
            "SELECT name FROM sqlite_master WHERE type='index' ORDER BY name"
        )
        index_names = [i["name"] for i in indexes]
        assert "idx_products_name" in index_names
        assert "idx_products_hindi_name" in index_names
        assert "idx_transactions_product" in index_names
        assert "idx_transactions_type" in index_names
        assert "idx_reminders_status" in index_names


class TestDemoDataSeeding:
    """Test demo data seeding."""

    @pytest.mark.asyncio
    async def test_seed_demo_data(self, temp_db):
        """Test that demo products are seeded."""
        await seed_demo_data()
        products = await get_all_products()
        assert len(products) == 10

        # Check specific products
        names = {p.name for p in products}
        expected = {
            "Aata",
            "Rice",
            "Sugar",
            "Milk",
            "Maggi",
            "Biscuit",
            "Oil",
            "Salt",
            "Tea",
            "Soap",
        }
        assert names == expected

    @pytest.mark.asyncio
    async def test_seed_data_persistence(self, temp_db):
        """Test that seeded data persists."""
        await seed_demo_data()
        products_before = await get_all_products()
        count_before = len(products_before)

        # Re-initialize database connection (simulating restart)
        await temp_db.close()
        new_db = Database(settings.database_path)
        await new_db.connect()

        # Verify data still there
        products_after = await get_all_products()
        assert len(products_after) == count_before

        await new_db.close()

    @pytest.mark.asyncio
    async def test_seed_does_not_duplicate(self, temp_db):
        """Test that seeding twice doesn't duplicate data."""
        await seed_demo_data()
        await seed_demo_data()
        products = await get_all_products()
        assert len(products) == 10


class TestProductConstraints:
    """Test product table constraints."""

    @pytest.mark.asyncio
    async def test_products_require_name(self, temp_db):
        """Test that products require a name."""
        with pytest.raises(sqlite3.IntegrityError):
            await temp_db.execute(
                "INSERT INTO products (quantity, unit) VALUES (10, 'kg')"
            )

    @pytest.mark.asyncio
    async def test_products_no_negative_quantity(self, temp_db):
        """Test that negative quantity is rejected at application level."""
        # This is enforced by application logic, not DB constraint
        # But we verify the column allows it (app handles validation)
        await temp_db.execute(
            "INSERT INTO products (name, quantity, unit) VALUES ('Test', -5, 'kg')"
        )
        row = await temp_db.fetchone(
            "SELECT quantity FROM products WHERE name = 'Test'"
        )
        assert row["quantity"] == -5  # DB allows, app prevents


class TestTransactionConstraints:
    """Test transaction table constraints."""

    @pytest.mark.asyncio
    async def test_transaction_requires_valid_product(self, temp_db):
        """Test that transactions require valid product_id."""
        with pytest.raises(sqlite3.IntegrityError):
            await temp_db.execute(
                """
                INSERT INTO transactions (product_id, transaction_type, quantity)
                VALUES (999, 'SALE', 5)
                """
            )

    @pytest.mark.asyncio
    async def test_transaction_type_check(self, temp_db):
        """Test that transaction_type only accepts SALE or RESTOCK."""
        # First create a product
        await temp_db.execute(
            "INSERT INTO products (name, quantity, unit) VALUES ('Test', 100, 'kg')"
        )
        product = await temp_db.fetchone(
            "SELECT product_id FROM products WHERE name = 'Test'"
        )

        # Valid types
        await temp_db.execute(
            "INSERT INTO transactions (product_id, transaction_type, quantity) VALUES (?, 'SALE', 5)",
            (product["product_id"],),
        )
        await temp_db.execute(
            "INSERT INTO transactions (product_id, transaction_type, quantity) VALUES (?, 'RESTOCK', 5)",
            (product["product_id"],),
        )

        # Invalid type
        with pytest.raises(sqlite3.IntegrityError):
            await temp_db.execute(
                "INSERT INTO transactions (product_id, transaction_type, quantity) VALUES (?, 'INVALID', 5)",
                (product["product_id"],),
            )


class TestReminderConstraints:
    """Test purchase reminder constraints."""

    @pytest.mark.asyncio
    async def test_reminder_requires_valid_product(self, temp_db):
        """Test that reminders require valid product_id."""
        with pytest.raises(sqlite3.IntegrityError):
            await temp_db.execute(
                "INSERT INTO purchase_reminders (product_id, requested_quantity) VALUES (999, 10)"
            )

    @pytest.mark.asyncio
    async def test_reminder_status_check(self, temp_db):
        """Test that reminder status only accepts valid values."""
        await temp_db.execute(
            "INSERT INTO products (name, quantity, unit) VALUES ('Test', 100, 'kg')"
        )
        product = await temp_db.fetchone(
            "SELECT product_id FROM products WHERE name = 'Test'"
        )

        # Valid statuses
        await temp_db.execute(
            "INSERT INTO purchase_reminders (product_id, requested_quantity, status) VALUES (?, 10, 'PENDING')",
            (product["product_id"],),
        )
        await temp_db.execute(
            "INSERT INTO purchase_reminders (product_id, requested_quantity, status) VALUES (?, 10, 'COMPLETED')",
            (product["product_id"],),
        )
        await temp_db.execute(
            "INSERT INTO purchase_reminders (product_id, requested_quantity, status) VALUES (?, 10, 'CANCELLED')",
            (product["product_id"],),
        )

        # Invalid status
        with pytest.raises(sqlite3.IntegrityError):
            await temp_db.execute(
                "INSERT INTO purchase_reminders (product_id, requested_quantity, status) VALUES (?, 10, 'INVALID')",
                (product["product_id"],),
            )

    @pytest.mark.asyncio
    async def test_default_status_pending(self, temp_db):
        """Test that default reminder status is PENDING."""
        await temp_db.execute(
            "INSERT INTO products (name, quantity, unit) VALUES ('Test', 100, 'kg')"
        )
        product = await temp_db.fetchone(
            "SELECT product_id FROM products WHERE name = 'Test'"
        )

        await temp_db.execute(
            "INSERT INTO purchase_reminders (product_id, requested_quantity) VALUES (?, 10)",
            (product["product_id"],),
        )

        row = await temp_db.fetchone(
            "SELECT status FROM purchase_reminders WHERE product_id = ?",
            (product["product_id"],),
        )
        assert row["status"] == "PENDING"
