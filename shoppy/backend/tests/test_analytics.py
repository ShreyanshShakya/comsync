"""Analytics service tests."""

import pytest
from datetime import date, timedelta
from backend.database.db import Database, close_database, settings
from backend.services.transactions import record_sale
from backend.services.inventory import find_product_by_name, add_inventory
from backend.services.analytics import get_daily_summary, get_sales_by_date_range
from backend.database.seed import seed_demo_data


class TestDailySummary:
    """Test daily sales summary."""

    @pytest.mark.asyncio
    async def test_daily_summary_no_sales(self, seeded_db):
        """Test daily summary with no sales."""
        summary = await get_daily_summary()

        assert summary.total_sales_amount == 0.0
        assert summary.total_transactions == 0
        assert summary.total_quantity_sold == 0.0
        assert len(summary.product_breakdown) == 0

    @pytest.mark.asyncio
    async def test_daily_summary_single_sale(self, seeded_db):
        """Test daily summary with a single sale."""
        product = await find_product_by_name("Rice")  # 60/kg
        await record_sale("Rice", 5, "kg")

        summary = await get_daily_summary()

        assert summary.total_sales_amount == 300.0  # 5 * 60
        assert summary.total_transactions == 1
        assert summary.total_quantity_sold == 5.0
        assert len(summary.product_breakdown) == 1
        assert summary.product_breakdown[0].product_name == "Rice"
        assert summary.product_breakdown[0].quantity_sold == 5.0
        assert summary.product_breakdown[0].revenue == 300.0
        assert summary.product_breakdown[0].transaction_count == 1

    @pytest.mark.asyncio
    async def test_daily_summary_multiple_sales_same_product(self, seeded_db):
        """Test daily summary with multiple sales of same product."""
        await record_sale("Rice", 2, "kg")  # 120
        await record_sale("Rice", 3, "kg")  # 180

        summary = await get_daily_summary()

        assert summary.total_sales_amount == 300.0
        assert summary.total_transactions == 2
        assert summary.total_quantity_sold == 5.0
        assert len(summary.product_breakdown) == 1
        assert summary.product_breakdown[0].quantity_sold == 5.0
        assert summary.product_breakdown[0].transaction_count == 2

    @pytest.mark.asyncio
    async def test_daily_summary_multiple_products(self, seeded_db):
        """Test daily summary with sales of multiple products."""
        await record_sale("Rice", 5, "kg")   # 300
        await record_sale("Aata", 10, "kg")  # 400 (40/kg)
        await record_sale("Sugar", 2, "kg")  # 90 (45/kg)

        summary = await get_daily_summary()

        assert summary.total_sales_amount == 790.0
        assert summary.total_transactions == 3
        assert summary.total_quantity_sold == 17.0
        assert len(summary.product_breakdown) == 3

        # Should be ordered by revenue descending
        assert summary.product_breakdown[0].product_name == "Aata"
        assert summary.product_breakdown[0].revenue == 400.0
        assert summary.product_breakdown[1].product_name == "Rice"
        assert summary.product_breakdown[1].revenue == 300.0
        assert summary.product_breakdown[2].product_name == "Sugar"
        assert summary.product_breakdown[2].revenue == 90.0

    @pytest.mark.asyncio
    async def test_daily_summary_excludes_restocks(self, seeded_db):
        """Test that daily summary only includes SALE transactions."""
        await record_sale("Rice", 5, "kg")  # SALE
        await add_inventory("Rice", 10, "kg")  # RESTOCK

        summary = await get_daily_summary()

        # Only the sale should count
        assert summary.total_sales_amount == 300.0
        assert summary.total_transactions == 1
        assert summary.total_quantity_sold == 5.0

    @pytest.mark.asyncio
    async def test_daily_summary_specific_date(self, seeded_db):
        """Test daily summary for a specific date."""
        from datetime import date, timedelta
        yesterday = date.today() - timedelta(days=1)

        await record_sale("Rice", 5, "kg")

        today_summary = await get_daily_summary()
        yesterday_summary = await get_daily_summary(yesterday)

        assert today_summary.total_sales_amount == 300.0
        assert yesterday_summary.total_sales_amount == 0.0


class TestSalesByDateRange:
    """Test sales by date range."""

    @pytest.mark.asyncio
    async def test_sales_by_date_range(self, seeded_db):
        """Test getting sales for a date range."""
        today = date.today()
        yesterday = today - timedelta(days=1)

        # We can't easily test historical dates without manipulating timestamps
        # So test that the function runs without error
        summaries = await get_sales_by_date_range(yesterday, today)
        assert len(summaries) == 2
        assert all(isinstance(s, type(summaries[0])) for s in summaries)