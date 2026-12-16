"""Inventory management service."""

from dataclasses import dataclass
from typing import Optional

from backend.database.db import get_database
from backend.database.seed import TRANSLITERATED_NAMES


@dataclass
class Product:
    """Product data class."""
    product_id: int
    name: str
    hindi_name: Optional[str]
    category: Optional[str]
    quantity: float
    unit: str
    low_stock_threshold: float
    selling_price: float
    created_at: str
    updated_at: str

    @property
    def is_low_stock(self) -> bool:
        """Check if product is at or below low stock threshold."""
        return self.quantity <= self.low_stock_threshold

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "product_id": self.product_id,
            "name": self.name,
            "hindi_name": self.hindi_name,
            "category": self.category,
            "quantity": self.quantity,
            "unit": self.unit,
            "low_stock_threshold": self.low_stock_threshold,
            "selling_price": self.selling_price,
            "is_low_stock": self.is_low_stock,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class InventoryResult:
    """Result of an inventory operation."""
    success: bool
    product: Optional[Product] = None
    message: str = ""
    error: Optional[str] = None


def _row_to_product(row) -> Product:
    """Convert database row to Product."""
    return Product(
        product_id=row["product_id"],
        name=row["name"],
        hindi_name=row["hindi_name"],
        category=row["category"],
        quantity=row["quantity"],
        unit=row["unit"],
        low_stock_threshold=row["low_stock_threshold"],
        selling_price=row["selling_price"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


async def find_product_by_name(name: str) -> Optional[Product]:
    """Find product by English or Hindi name (case-insensitive)."""
    db = get_database()
    name_lower = name.strip().lower()

    # First try exact match on name or hindi_name
    row = await db.fetchone(
        """
        SELECT * FROM products
        WHERE name = ? COLLATE NOCASE OR hindi_name = ? COLLATE NOCASE
        LIMIT 1
        """,
        (name.strip(), name.strip()),
    )
    if row:
        return _row_to_product(row)

    # Try transliterated Hindi names
    for eng_name, transliterations in TRANSLITERATED_NAMES.items():
        if name_lower in [t.lower() for t in transliterations]:
            row = await db.fetchone(
                "SELECT * FROM products WHERE name = ? COLLATE NOCASE LIMIT 1",
                (eng_name,),
            )
            if row:
                return _row_to_product(row)

    return None


async def find_product_by_id(product_id: int) -> Optional[Product]:
    """Find product by ID."""
    db = get_database()
    row = await db.fetchone("SELECT * FROM products WHERE product_id = ?", (product_id,))
    if row:
        return _row_to_product(row)
    return None


async def get_all_products() -> list[Product]:
    """Get all products ordered by name."""
    db = get_database()
    rows = await db.fetchall("SELECT * FROM products ORDER BY name COLLATE NOCASE")
    return [_row_to_product(row) for row in rows]


async def add_inventory(product_name: str, quantity: float, unit: str) -> InventoryResult:
    """
    Add inventory (restock) for a product.

    Args:
        product_name: Product name (English or Hindi)
        quantity: Quantity to add (must be positive)
        unit: Unit of measurement (must match product's unit)

    Returns:
        InventoryResult with updated product or error
    """
    if quantity <= 0:
        return InventoryResult(
            success=False,
            error="Quantity must be positive",
        )

    product = await find_product_by_name(product_name)
    if not product:
        return InventoryResult(
            success=False,
            error=f"Product '{product_name}' not found. Please add the product first.",
        )

    # Verify unit compatibility
    if product.unit.lower() != unit.lower():
        return InventoryResult(
            success=False,
            error=f"Unit mismatch: product uses '{product.unit}', got '{unit}'",
        )

    db = get_database()

    async with db.transaction() as conn:
        # Update product quantity
        new_quantity = product.quantity + quantity
        await conn.execute(
            "UPDATE products SET quantity = ?, updated_at = CURRENT_TIMESTAMP WHERE product_id = ?",
            (new_quantity, product.product_id),
        )

        # Record RESTOCK transaction
        await conn.execute(
            """
            INSERT INTO transactions (product_id, transaction_type, quantity, unit_price, total_amount)
            VALUES (?, 'RESTOCK', ?, ?, ?)
            """,
            (product.product_id, quantity, product.selling_price, quantity * product.selling_price),
        )

        # Fetch updated product
        row = await conn.execute("SELECT * FROM products WHERE product_id = ?", (product.product_id,))
        updated = await row.fetchone()
        updated_product = _row_to_product(updated)

    return InventoryResult(
        success=True,
        product=updated_product,
        message=f"Added {quantity} {unit} of {product.name}. Total stock: {updated_product.quantity} {unit}",
    )


async def check_inventory(product_name: str) -> InventoryResult:
    """
    Check current inventory for a product.

    Args:
        product_name: Product name (English or Hindi)

    Returns:
        InventoryResult with product info or error
    """
    product = await find_product_by_name(product_name)
    if not product:
        return InventoryResult(
            success=False,
            error=f"Product '{product_name}' not found",
        )

    return InventoryResult(
        success=True,
        product=product,
        message=f"{product.name}: {product.quantity} {product.unit} available",
    )


async def get_low_stock_products() -> list[Product]:
    """Get all products at or below their low stock threshold."""
    db = get_database()
    rows = await db.fetchall(
        """
        SELECT * FROM products
        WHERE quantity <= low_stock_threshold
        ORDER BY (quantity / low_stock_threshold) ASC, name COLLATE NOCASE
        """
    )
    return [_row_to_product(row) for row in rows]


async def validate_sale_quantity(product_name: str, quantity: float, unit: str) -> InventoryResult:
    """
    Validate if a sale quantity is available.

    Args:
        product_name: Product name
        quantity: Requested quantity
        unit: Unit of measurement

    Returns:
        InventoryResult with product if valid, error if not
    """
    if quantity <= 0:
        return InventoryResult(
            success=False,
            error="Quantity must be positive",
        )

    product = await find_product_by_name(product_name)
    if not product:
        return InventoryResult(
            success=False,
            error=f"Product '{product_name}' not found",
        )

    if product.unit.lower() != unit.lower():
        return InventoryResult(
            success=False,
            error=f"Unit mismatch: product uses '{product.unit}', got '{unit}'",
        )

    if product.quantity < quantity:
        return InventoryResult(
            success=False,
            product=product,
            error=f"Insufficient stock: only {product.quantity} {product.unit} available, requested {quantity} {unit}",
        )

    return InventoryResult(success=True, product=product)