"""Transaction service tests."""

import pytest

from backend.services.inventory import find_product_by_name
from backend.services.transactions import (
    get_recent_transactions,
    get_transactions_by_product,
    get_transactions_by_type,
    record_sale,
)


class TestRecordSale:
    """Test sale recording."""

    @pytest.mark.asyncio
    async def test_record_sale_decreases_stock(self, seeded_db):
        """Test that recording a sale decreases stock."""
        product = await find_product_by_name("Rice")
        initial_qty = product.quantity

        result = await record_sale("Rice", 5, "kg")

        assert result.success
        assert result.product.quantity == initial_qty - 5
        assert result.transaction is not None
        assert result.transaction.transaction_type == "SALE"
        assert result.transaction.quantity == 5

    @pytest.mark.asyncio
    async def test_record_sale_creates_transaction(self, seeded_db):
        """Test that sale creates a SALE transaction."""
        initial_txns = await get_transactions_by_type("SALE")
        initial_count = len(initial_txns)

        result = await record_sale("Rice", 3, "kg")

        assert result.success
        new_txns = await get_transactions_by_type("SALE")
        assert len(new_txns) == initial_count + 1
        assert new_txns[0].transaction_type == "SALE"
        assert new_txns[0].product_name == "Rice"

    @pytest.mark.asyncio
    async def test_record_sale_calculates_amount_correctly(self, seeded_db):
        """Test that sale amount is calculated using selling price."""
        product = await find_product_by_name("Rice")  # Price: 60/kg
        result = await record_sale("Rice", 5, "kg")

        assert result.success
        assert result.transaction.unit_price == 60.0
        assert result.transaction.total_amount == 300.0  # 5 * 60

    @pytest.mark.asyncio
    async def test_record_sale_insufficient_stock_rejected(self, seeded_db):
        """Test that insufficient stock sale is rejected."""
        product = await find_product_by_name("Tea")  # 8kg

        result = await record_sale("Tea", 10, "kg")

        assert not result.success
        assert result.product is not None
        assert result.product.quantity == 8  # Unchanged
        assert "insufficient" in result.error.lower()

        # Verify no transaction was created
        txns = await get_transactions_by_product(product.product_id)
        sale_txns = [t for t in txns if t.transaction_type == "SALE"]
        assert len(sale_txns) == 0

    @pytest.mark.asyncio
    async def test_record_sale_insufficient_stock_error_message(self, seeded_db):
        """Test that error message shows available quantity."""
        result = await record_sale("Tea", 10, "kg")

        assert not result.success
        assert "8" in result.error  # Available quantity
        assert "10" in result.error  # Requested quantity

    @pytest.mark.asyncio
    async def test_record_sale_rejects_negative_quantity(self, seeded_db):
        """Test that negative quantity is rejected."""
        result = await record_sale("Rice", -5, "kg")
        assert not result.success
        assert "positive" in result.error.lower()

    @pytest.mark.asyncio
    async def test_record_sale_rejects_zero_quantity(self, seeded_db):
        """Test that zero quantity is rejected."""
        result = await record_sale("Rice", 0, "kg")
        assert not result.success

    @pytest.mark.asyncio
    async def test_record_sale_rejects_unit_mismatch(self, seeded_db):
        """Test that unit mismatch is rejected."""
        result = await record_sale("Rice", 5, "litre")
        assert not result.success
        assert "mismatch" in result.error.lower()

    @pytest.mark.asyncio
    async def test_record_sale_rejects_unknown_product(self, seeded_db):
        """Test that unknown product is rejected."""
        result = await record_sale("UnknownProduct", 5, "kg")
        assert not result.success
        assert "not found" in result.error.lower()

    @pytest.mark.asyncio
    async def test_record_sale_atomicity(self, seeded_db):
        """Test that sale is atomic - stock and transaction together or neither."""
        product = await find_product_by_name("Tea")  # 8kg
        initial_qty = product.quantity

        # Try to sell more than available
        result = await record_sale("Tea", 10, "kg")

        assert not result.success

        # Verify stock unchanged
        product_after = await find_product_by_name("Tea")
        assert product_after.quantity == initial_qty

        # Verify no transaction created
        txns = await get_transactions_by_product(product.product_id)
        sale_txns = [t for t in txns if t.transaction_type == "SALE"]
        assert len(sale_txns) == 0

    @pytest.mark.asyncio
    async def test_concurrent_sales_cannot_oversell_stock(self, seeded_db):
        """Concurrent requests must not sell more stock than is available."""
        import asyncio

        product = await find_product_by_name("Tea")
        assert product.quantity == 8

        results = await asyncio.gather(
            record_sale("Tea", 5, "kg"),
            record_sale("Tea", 5, "kg"),
        )

        assert sum(result.success for result in results) == 1
        rejected = next(result for result in results if not result.success)
        assert "insufficient stock" in rejected.error.lower()

        product_after = await find_product_by_name("Tea")
        assert product_after.quantity == 3
        sales = await get_transactions_by_product(product.product_id)
        assert sum(t.quantity for t in sales if t.transaction_type == "SALE") == 5


class TestTransactionQueries:
    """Test transaction query functions."""

    @pytest.mark.asyncio
    async def test_get_recent_transactions(self, seeded_db):
        """Test getting recent transactions."""
        await record_sale("Rice", 2, "kg")
        await record_sale("Aata", 1, "kg")

        txns = await get_recent_transactions(limit=10)
        assert len(txns) >= 2
        # Should be ordered by timestamp descending
        assert txns[0].timestamp >= txns[1].timestamp

    @pytest.mark.asyncio
    async def test_get_transactions_by_product(self, seeded_db):
        """Test getting transactions for a specific product."""
        product = await find_product_by_name("Rice")
        await record_sale("Rice", 2, "kg")
        await record_sale("Rice", 3, "kg")

        txns = await get_transactions_by_product(product.product_id)
        rice_txns = [t for t in txns if t.product_name == "Rice"]
        assert len(rice_txns) >= 2

    @pytest.mark.asyncio
    async def test_get_transactions_by_type(self, seeded_db):
        """Test getting transactions by type."""
        await record_sale("Rice", 2, "kg")  # SALE
        await record_sale("Aata", 1, "kg")  # SALE

        sales = await get_transactions_by_type("SALE")
        assert len(sales) >= 2
        assert all(t.transaction_type == "SALE" for t in sales)

        restocks = await get_transactions_by_type("RESTOCK")
        assert all(t.transaction_type == "RESTOCK" for t in restocks)