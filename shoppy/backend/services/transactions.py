"""Transaction recording service."""

from dataclasses import dataclass
from typing import Optional
from datetime import datetime
from zoneinfo import ZoneInfo

from backend.database.db import get_database
from backend.services.inventory import (
    Product,
    InventoryResult,
    find_product_by_name,
    validate_sale_quantity,
)
from backend.config import settings


@dataclass
class Transaction:
    """Transaction data class."""
    transaction_id: int
    product_id: int
    product_name: str
    transaction_type: str  # SALE or RESTOCK
    quantity: float
    unit_price: float
    total_amount: float
    timestamp: str

    def to_dict(self) -> dict:
        return {
            "transaction_id": self.transaction_id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "transaction_type": self.transaction_type,
            "quantity": self.quantity,
            "unit_price": self.unit_price,
            "total_amount": self.total_amount,
            "timestamp": self.timestamp,
        }


@dataclass
class SaleResult:
    """Result of a sale operation."""
    success: bool
    transaction: Optional[Transaction] = None
    product: Optional[Product] = None
    message: str = ""
    error: Optional[str] = None


def _row_to_transaction(row, product_name: str) -> Transaction:
    """Convert database row to Transaction."""
    return Transaction(
        transaction_id=row["transaction_id"],
        product_id=row["product_id"],
        product_name=product_name,
        transaction_type=row["transaction_type"],
        quantity=row["quantity"],
        unit_price=row["unit_price"],
        total_amount=row["total_amount"],
        timestamp=row["timestamp"],
    )


async def record_sale(product_name: str, quantity: float, unit: str) -> SaleResult:
    """
    Record a sale transaction.

    Args:
        product_name: Product name (English or Hindi)
        quantity: Quantity sold (must be positive)
        unit: Unit of measurement (must match product's unit)

    Returns:
        SaleResult with transaction details or error
    """
    # Validate sale
    validation = await validate_sale_quantity(product_name, quantity, unit)
    if not validation.success:
        return SaleResult(
            success=False,
            product=validation.product,
            error=validation.error,
        )

    product = validation.product
    assert product is not None

    # Calculate amounts
    unit_price = product.selling_price
    total_amount = quantity * unit_price
    new_quantity = product.quantity - quantity

    db = get_database()
    tz = ZoneInfo(settings.timezone)
    timestamp = datetime.now(tz).isoformat()

    async with db.transaction() as conn:
        # Decrease inventory
        await conn.execute(
            "UPDATE products SET quantity = ?, updated_at = CURRENT_TIMESTAMP WHERE product_id = ?",
            (new_quantity, product.product_id),
        )

        # Insert SALE transaction
        cursor = await conn.execute(
            """
            INSERT INTO transactions (product_id, transaction_type, quantity, unit_price, total_amount, timestamp)
            VALUES (?, 'SALE', ?, ?, ?, ?)
            """,
            (product.product_id, quantity, unit_price, total_amount, timestamp),
        )
        transaction_id = cursor.lastrowid

        # Fetch the created transaction
        row = await conn.execute(
            "SELECT * FROM transactions WHERE transaction_id = ?",
            (transaction_id,),
        )
        txn_row = await row.fetchone()

    transaction = _row_to_transaction(txn_row, product.name)
    updated_product = Product(
        product_id=product.product_id,
        name=product.name,
        hindi_name=product.hindi_name,
        category=product.category,
        quantity=new_quantity,
        unit=product.unit,
        low_stock_threshold=product.low_stock_threshold,
        selling_price=product.selling_price,
        created_at=product.created_at,
        updated_at=datetime.now(tz).isoformat(),
    )

    return SaleResult(
        success=True,
        transaction=transaction,
        product=updated_product,
        message=f"Sale recorded: {quantity} {unit} of {product.name} for ₹{total_amount:.2f}. Remaining: {new_quantity} {unit}",
    )


async def get_recent_transactions(limit: int = 50) -> list[Transaction]:
    """Get recent transactions with product names."""
    db = get_database()
    rows = await db.fetchall(
        """
        SELECT t.*, p.name as product_name
        FROM transactions t
        JOIN products p ON t.product_id = p.product_id
        ORDER BY t.timestamp DESC
        LIMIT ?
        """,
        (limit,),
    )
    return [_row_to_transaction(row, row["product_name"]) for row in rows]


async def get_transactions_by_product(product_id: int) -> list[Transaction]:
    """Get all transactions for a specific product."""
    db = get_database()
    rows = await db.fetchall(
        """
        SELECT t.*, p.name as product_name
        FROM transactions t
        JOIN products p ON t.product_id = p.product_id
        WHERE t.product_id = ?
        ORDER BY t.timestamp DESC
        """,
        (product_id,),
    )
    return [_row_to_transaction(row, row["product_name"]) for row in rows]


async def get_transactions_by_type(transaction_type: str, limit: int = 100) -> list[Transaction]:
    """Get transactions by type (SALE or RESTOCK)."""
    db = get_database()
    rows = await db.fetchall(
        """
        SELECT t.*, p.name as product_name
        FROM transactions t
        JOIN products p ON t.product_id = p.product_id
        WHERE t.transaction_type = ?
        ORDER BY t.timestamp DESC
        LIMIT ?
        """,
        (transaction_type, limit),
    )
    return [_row_to_transaction(row, row["product_name"]) for row in rows]