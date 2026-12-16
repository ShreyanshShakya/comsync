"""Analytics and reporting service."""

from dataclasses import dataclass
from typing import Optional
from datetime import date, datetime
from zoneinfo import ZoneInfo

from backend.database.db import get_database
from backend.config import settings


@dataclass
class ProductSales:
    """Sales breakdown for a single product."""
    product_id: int
    product_name: str
    category: Optional[str]
    quantity_sold: float
    unit: str
    revenue: float
    transaction_count: int


@dataclass
class DailySummary:
    """Daily sales summary."""
    date: str
    total_sales_amount: float
    total_transactions: int
    total_quantity_sold: float
    product_breakdown: list[ProductSales]

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "total_sales_amount": self.total_sales_amount,
            "total_transactions": self.total_transactions,
            "total_quantity_sold": self.total_quantity_sold,
            "product_breakdown": [
                {
                    "product_id": p.product_id,
                    "product_name": p.product_name,
                    "category": p.category,
                    "quantity_sold": p.quantity_sold,
                    "unit": p.unit,
                    "revenue": p.revenue,
                    "transaction_count": p.transaction_count,
                }
                for p in self.product_breakdown
            ],
        }


def _get_date_bounds(target_date: Optional[date] = None) -> tuple[str, str]:
    """Get start and end timestamps for a given date in app timezone."""
    tz = ZoneInfo(settings.timezone)
    if target_date is None:
        target_date = datetime.now(tz).date()

    start = datetime.combine(target_date, datetime.min.time(), tzinfo=tz).isoformat()
    end = datetime.combine(target_date, datetime.max.time(), tzinfo=tz).isoformat()
    return start, end


async def get_daily_summary(target_date: Optional[date] = None) -> DailySummary:
    """
    Get daily sales summary.

    Args:
        target_date: Date to summarize (defaults to today in app timezone)

    Returns:
        DailySummary with sales totals and product breakdown
    """
    tz = ZoneInfo(settings.timezone)
    if target_date is None:
        target_date = datetime.now(tz).date()

    date_str = target_date.isoformat()
    start_ts, end_ts = _get_date_bounds(target_date)

    db = get_database()

    # Get overall totals for SALE transactions only
    totals_row = await db.fetchone(
        """
        SELECT
            COALESCE(SUM(total_amount), 0) as total_sales,
            COUNT(*) as transaction_count,
            COALESCE(SUM(quantity), 0) as total_quantity
        FROM transactions
        WHERE transaction_type = 'SALE'
        AND timestamp >= ? AND timestamp <= ?
        """,
        (start_ts, end_ts),
    )

    total_sales = totals_row["total_sales"] if totals_row else 0.0
    total_transactions = totals_row["transaction_count"] if totals_row else 0
    total_quantity = totals_row["total_quantity"] if totals_row else 0.0

    # Get product-wise breakdown
    product_rows = await db.fetchall(
        """
        SELECT
            p.product_id,
            p.name as product_name,
            p.category,
            p.unit,
            COALESCE(SUM(t.quantity), 0) as quantity_sold,
            COALESCE(SUM(t.total_amount), 0) as revenue,
            COUNT(t.transaction_id) as transaction_count
        FROM transactions t
        JOIN products p ON t.product_id = p.product_id
        WHERE t.transaction_type = 'SALE'
        AND t.timestamp >= ? AND t.timestamp <= ?
        GROUP BY p.product_id, p.name, p.category, p.unit
        ORDER BY revenue DESC
        """,
        (start_ts, end_ts),
    )

    product_breakdown = [
        ProductSales(
            product_id=row["product_id"],
            product_name=row["product_name"],
            category=row["category"],
            quantity_sold=row["quantity_sold"],
            unit=row["unit"],
            revenue=row["revenue"],
            transaction_count=row["transaction_count"],
        )
        for row in product_rows
    ]

    return DailySummary(
        date=date_str,
        total_sales_amount=total_sales,
        total_transactions=total_transactions,
        total_quantity_sold=total_quantity,
        product_breakdown=product_breakdown,
    )


async def get_sales_by_date_range(start_date: date, end_date: date) -> list[DailySummary]:
    """Get daily summaries for a date range."""
    summaries = []
    current = start_date
    while current <= end_date:
        summaries.append(await get_daily_summary(current))
        current = date.fromordinal(current.toordinal() + 1)
    return summaries