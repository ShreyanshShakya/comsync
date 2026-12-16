"""Inventory service tests."""

import pytest
from backend.database.db import Database, close_database, settings
from backend.services.inventory import (
    find_product_by_name,
    find_product_by_id,
    get_all_products,
    add_inventory,
    check_inventory,
    get_low_stock_products,
    validate_sale_quantity,
)
from backend.database.seed import seed_demo_data


class TestProductLookup:
    """Test product lookup functionality."""

    @pytest.mark.asyncio
    async def test_find_by_english_name(self, seeded_db):
        """Test finding product by English name."""
        product = await find_product_by_name("Rice")
        assert product is not None
        assert product.name == "Rice"

    @pytest.mark.asyncio
    async def test_find_by_hindi_name(self, seeded_db):
        """Test finding product by Hindi name."""
        product = await find_product_by_name("चावल")
        assert product is not None
        assert product.name == "Rice"

    @pytest.mark.asyncio
    async def test_find_by_transliterated_hindi(self, seeded_db):
        """Test finding product by transliterated Hindi name."""
        product = await find_product_by_name("chawal")
        assert product is not None
        assert product.name == "Rice"

    @pytest.mark.asyncio
    async def test_find_case_insensitive(self, seeded_db):
        """Test case-insensitive search."""
        product = await find_product_by_name("rice")
        assert product is not None
        assert product.name == "Rice"

        product = await find_product_by_name("RICE")
        assert product is not None
        assert product.name == "Rice"

    @pytest.mark.asyncio
    async def test_find_nonexistent(self, seeded_db):
        """Test finding non-existent product returns None."""
        product = await find_product_by_name("Nonexistent")
        assert product is None

    @pytest.mark.asyncio
    async def test_find_by_id(self, seeded_db):
        """Test finding product by ID."""
        product = await find_product_by_name("Rice")
        found = await find_product_by_id(product.product_id)
        assert found is not None
        assert found.product_id == product.product_id


class TestInventoryOperations:
    """Test inventory operations."""

    @pytest.mark.asyncio
    async def test_add_inventory_increases_stock(self, seeded_db):
        """Test that adding inventory increases stock."""
        # Get initial stock
        product = await find_product_by_name("Rice")
        initial_qty = product.quantity

        # Add inventory
        result = await add_inventory("Rice", 10, "kg")

        assert result.success
        assert result.product.quantity == initial_qty + 10
        assert "Added 10 kg" in result.message

    @pytest.mark.asyncio
    async def test_add_inventory_creates_restock_transaction(self, seeded_db):
        """Test that adding inventory creates a RESTOCK transaction."""
        from backend.services.transactions import get_transactions_by_type

        initial_txns = await get_transactions_by_type("RESTOCK")
        initial_count = len(initial_txns)

        await add_inventory("Rice", 5, "kg")

        new_txns = await get_transactions_by_type("RESTOCK")
        assert len(new_txns) == initial_count + 1
        assert new_txns[0].transaction_type == "RESTOCK"
        assert new_txns[0].quantity == 5

    @pytest.mark.asyncio
    async def test_add_inventory_rejects_negative_quantity(self, seeded_db):
        """Test that adding negative quantity is rejected."""
        result = await add_inventory("Rice", -5, "kg")
        assert not result.success
        assert "positive" in result.error.lower()

    @pytest.mark.asyncio
    async def test_add_inventory_rejects_zero_quantity(self, seeded_db):
        """Test that adding zero quantity is rejected."""
        result = await add_inventory("Rice", 0, "kg")
        assert not result.success

    @pytest.mark.asyncio
    async def test_add_inventory_rejects_unit_mismatch(self, seeded_db):
        """Test that unit mismatch is rejected."""
        result = await add_inventory("Rice", 10, "litre")
        assert not result.success
        assert "mismatch" in result.error.lower()

    @pytest.mark.asyncio
    async def test_add_inventory_rejects_unknown_product(self, seeded_db):
        """Test that unknown product is rejected."""
        result = await add_inventory("UnknownProduct", 10, "kg")
        assert not result.success
        assert "not found" in result.error.lower()

    @pytest.mark.asyncio
    async def test_check_inventory(self, seeded_db):
        """Test checking inventory."""
        result = await check_inventory("Rice")
        assert result.success
        assert result.product is not None
        assert result.product.name == "Rice"

    @pytest.mark.asyncio
    async def test_check_inventory_unknown_product(self, seeded_db):
        """Test checking inventory for unknown product."""
        result = await check_inventory("UnknownProduct")
        assert not result.success
        assert "not found" in result.error.lower()


class TestLowStockDetection:
    """Test low stock detection."""

    @pytest.mark.asyncio
    async def test_get_low_stock_products(self, seeded_db):
        """Test getting low stock products."""
        # Tea has 8kg with threshold 2 - not low stock
        # Oil has 12L with threshold 3 - not low stock
        # But we can manipulate to test

        # First verify current low stock products
        low_stock = await get_low_stock_products()
        # With demo data, no products should be low stock initially
        # (all quantities > thresholds)

        # Make a product low stock by selling
        from backend.services.transactions import record_sale
        await record_sale("Tea", 7, "kg")  # Leaves 1kg, threshold is 2

        low_stock = await get_low_stock_products()
        tea_low = [p for p in low_stock if p.name == "Tea"]
        assert len(tea_low) == 1
        assert tea_low[0].is_low_stock

    @pytest.mark.asyncio
    async def test_low_stock_ordering(self, seeded_db):
        """Test that low stock products are ordered by severity."""
        from backend.services.transactions import record_sale

        # Make multiple products low stock
        await record_sale("Tea", 7, "kg")  # 1 left, threshold 2 = 50%
        await record_sale("Oil", 10, "litre")  # 2 left, threshold 3 = 67%

        low_stock = await get_low_stock_products()
        # Tea should come first (more severe)
        assert low_stock[0].name == "Tea"
        assert low_stock[1].name == "Oil"


class TestSaleValidation:
    """Test sale quantity validation."""

    @pytest.mark.asyncio
    async def test_validate_sale_quantity_success(self, seeded_db):
        """Test validating available quantity."""
        result = await validate_sale_quantity("Rice", 5, "kg")
        assert result.success
        assert result.product is not None

    @pytest.mark.asyncio
    async def test_validate_sale_insufficient_stock(self, seeded_db):
        """Test validating insufficient stock."""
        product = await find_product_by_name("Tea")  # 8kg
        result = await validate_sale_quantity("Tea", 10, "kg")
        assert not result.success
        assert result.product is not None
        assert "insufficient" in result.error.lower()
        assert str(product.quantity) in result.error

    @pytest.mark.asyncio
    async def test_validate_sale_negative_quantity(self, seeded_db):
        """Test validating negative quantity."""
        result = await validate_sale_quantity("Rice", -5, "kg")
        assert not result.success
        assert "positive" in result.error.lower()

    @pytest.mark.asyncio
    async def test_validate_sale_zero_quantity(self, seeded_db):
        """Test validating zero quantity."""
        result = await validate_sale_quantity("Rice", 0, "kg")
        assert not result.success

    @pytest.mark.asyncio
    async def test_validate_sale_unit_mismatch(self, seeded_db):
        """Test validating unit mismatch."""
        result = await validate_sale_quantity("Rice", 5, "litre")
        assert not result.success
        assert "mismatch" in result.error.lower()

    @pytest.mark.asyncio
    async def test_validate_sale_unknown_product(self, seeded_db):
        """Test validating unknown product."""
        result = await validate_sale_quantity("Unknown", 5, "kg")
        assert not result.success
        assert "not found" in result.error.lower()