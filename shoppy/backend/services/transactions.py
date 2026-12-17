"""Transaction recording service."""

from dataclasses import dataclass
import hashlib
import json
from datetime import datetime
from zoneinfo import ZoneInfo

from backend.config import settings
from backend.database.db import get_database
from backend.services.inventory import (
    Product,
    _row_to_product,
    resolve_product_candidates,
)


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
    transaction: Transaction | None = None
    product: Product | None = None
    message: str = ""
    error: str | None = None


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


async def record_sale(
    product_name: str, quantity: float, unit: str, request_id: str | None = None
) -> SaleResult:
    """
    Record a sale with inventory validation and mutation in one transaction.

    The product name is resolved before acquiring the write lock. The current
    stock, unit, conditional decrement, and transaction insert are then handled
    under BEGIN IMMEDIATE so concurrent requests cannot oversell inventory.
    """
    if quantity <= 0:
        return SaleResult(success=False, error="Quantity must be positive")

    resolution = await resolve_product_candidates(product_name)
    if resolution.status != "FOUND" or resolution.product is None:
        if resolution.status == "AMBIGUOUS":
            candidates = ", ".join(c.name for c in resolution.candidates)
            error = (
                f"Ambiguous product '{product_name}'. Please choose one: {candidates}"
            )
        else:
            error = f"Product '{product_name}' not found"
        return SaleResult(success=False, error=error)

    db = get_database()
    tz = ZoneInfo(settings.timezone)
    timestamp = datetime.now(tz).isoformat()

    fingerprint = hashlib.sha256(
        json.dumps(
            {
                "product_name": resolution.product.name.casefold(),
                "quantity": float(quantity),
                "unit": unit.casefold(),
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    async with db.transaction() as conn:
        # A repeated request ID returns the original sale instead of mutating stock.
        if request_id:
            cursor = await conn.execute(
                """
                SELECT t.*, p.name AS product_name, p.quantity AS current_quantity,
                       p.unit AS current_unit, p.low_stock_threshold,
                       p.selling_price, p.hindi_name, p.category,
                       p.created_at, p.updated_at
                FROM transactions t
                JOIN products p ON p.product_id = t.product_id
                WHERE t.request_id = ? AND t.transaction_type = 'SALE'
                """,
                (request_id,),
            )
            existing = await cursor.fetchone()
            if existing:
                if existing["request_fingerprint"] != fingerprint:
                    return SaleResult(
                        success=False,
                        error="This request ID has already been used for a different sale.",
                    )
                product_cursor = await conn.execute(
                    "SELECT * FROM products WHERE product_id = ?",
                    (existing["product_id"],),
                )
                product_row = await product_cursor.fetchone()
                current_product = _row_to_product(product_row)
                original_transaction = _row_to_transaction(
                    existing, existing["product_name"]
                )
                return SaleResult(
                    success=True,
                    transaction=original_transaction,
                    product=current_product,
                    message=(
                        f"Sale was already recorded: {existing['quantity']} "
                        f"{current_product.unit} of {existing['product_name']}. "
                        f"Current stock: {current_product.quantity} {current_product.unit}"
                    ),
                )

        # Re-read under the write lock: the earlier resolver result may be stale.
        cursor = await conn.execute(
            "SELECT * FROM products WHERE product_id = ?",
            (resolution.product.product_id,),
        )
        product_row = await cursor.fetchone()
        if product_row is None:
            return SaleResult(
                success=False, error=f"Product '{product_name}' not found"
            )

        product = _row_to_product(product_row)
        if product.unit.casefold() != unit.casefold():
            return SaleResult(
                success=False,
                product=product,
                error=f"Unit mismatch: product uses '{product.unit}', got '{unit}'",
            )

        if product.quantity < quantity:
            return SaleResult(
                success=False,
                product=product,
                error=(
                    f"Insufficient stock: only {product.quantity} {product.unit} "
                    f"available, requested {quantity} {unit}"
                ),
            )

        unit_price = product.selling_price
        total_amount = quantity * unit_price

        # The predicate is a second guard against overselling and documents the
        # invariant at the database mutation boundary.
        update_cursor = await conn.execute(
            """
            UPDATE products
            SET quantity = quantity - ?, updated_at = CURRENT_TIMESTAMP
            WHERE product_id = ? AND quantity >= ?
            """,
            (quantity, product.product_id, quantity),
        )
        if update_cursor.rowcount != 1:
            cursor = await conn.execute(
                "SELECT * FROM products WHERE product_id = ?",
                (product.product_id,),
            )
            current_row = await cursor.fetchone()
            current = _row_to_product(current_row) if current_row else None
            available = current.quantity if current else 0
            return SaleResult(
                success=False,
                product=current,
                error=(
                    f"Insufficient stock: only {available} {unit} available, "
                    f"requested {quantity} {unit}"
                ),
            )

        cursor = await conn.execute(
            """
            INSERT INTO transactions
                (product_id, transaction_type, quantity, unit_price, total_amount, timestamp,
                 request_id, request_fingerprint)
            VALUES (?, 'SALE', ?, ?, ?, ?, ?, ?)
            """,
            (
                product.product_id,
                quantity,
                unit_price,
                total_amount,
                timestamp,
                request_id,
                fingerprint if request_id else None,
            ),
        )
        transaction_id = cursor.lastrowid

        cursor = await conn.execute(
            "SELECT * FROM transactions WHERE transaction_id = ?",
            (transaction_id,),
        )
        transaction_row = await cursor.fetchone()

        cursor = await conn.execute(
            "SELECT * FROM products WHERE product_id = ?",
            (product.product_id,),
        )
        updated_row = await cursor.fetchone()
        updated_product = _row_to_product(updated_row)

    transaction = _row_to_transaction(transaction_row, product.name)
    return SaleResult(
        success=True,
        transaction=transaction,
        product=updated_product,
        message=(
            f"Sale recorded: {quantity} {unit} of {product.name} for "
            f"₹{total_amount:.2f}. Remaining: {updated_product.quantity} {unit}"
        ),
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


async def get_transactions_by_type(
    transaction_type: str, limit: int = 100
) -> list[Transaction]:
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
