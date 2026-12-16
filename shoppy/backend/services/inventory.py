"""Inventory management service."""

import re
from dataclasses import dataclass
from typing import Optional

from backend.database.db import get_database
from backend.database.seed import TRANSLITERATED_NAMES


@dataclass
class Product:
    """Product data class."""
    product_id: int
    name: str
    hindi_name: str | None
    category: str | None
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
    product: Optional["Product"] = None
    message: str = ""
    error: str | None = None


def _row_to_product(row) -> "Product":
    """Convert database row to Product."""
    from backend.agent.schemas import Product as SchemaProduct
    return SchemaProduct(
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


async def find_product_by_name(name: str) -> Optional["Product"]:
    """
    Find product by English or Hindi name (case-insensitive).
    Backward compatible - returns single product or None.
    """
    result = await resolve_product_candidates(name)
    if result.status == "FOUND":
        return result.product
    return None


async def resolve_product_candidates(name: str):
    """
    Find product candidates with ambiguity detection.
    Returns structured result with status: FOUND, NOT_FOUND, AMBIGUOUS.
    """
    from backend.agent.schemas import ProductCandidate, ProductResolutionResult
    
    db = get_database()
    name_lower = name.strip().lower()

    # Check for explicit alternatives pattern (e.g., "rice or aata", "chawal ya aata")
    explicit_alternatives = re.findall(r'\b(\w+)\s+(?:or|ya)\s+(\w+)\b', name_lower)
    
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
        product = _row_to_product(row)
        return ProductResolutionResult(
            status="FOUND",
            product=product,
            candidates=[],
            spoken_phrase=name
        )

    # Try transliterated Hindi names
    for eng_name, transliterations in TRANSLITERATED_NAMES.items():
        if name_lower in [t.lower() for t in transliterations]:
            row = await db.fetchone(
                "SELECT * FROM products WHERE name = ? COLLATE NOCASE LIMIT 1",
                (eng_name,),
            )
            if row:
                product = _row_to_product(row)
                return ProductResolutionResult(
                    status="FOUND",
                    product=product,
                    candidates=[],
                    spoken_phrase=name
                )

    # If explicit alternatives detected, check each alternative
    if explicit_alternatives:
        candidates = []
        for alt1, alt2 in explicit_alternatives:
            for alt in [alt1, alt2]:
                # Try exact match
                row = await db.fetchone(
                    """
                    SELECT * FROM products
                    WHERE name = ? COLLATE NOCASE OR hindi_name = ? COLLATE NOCASE
                    LIMIT 1
                    """,
                    (alt, alt),
                )
                if row:
                    product = _row_to_product(row)
                    candidates.append(ProductCandidate(
                        name=product.name,
                        hindi_name=product.hindi_name,
                        category=product.category
                    ))
                else:
                    # Try transliteration
                    for eng_name, transliterations in TRANSLITERATED_NAMES.items():
                        if alt.lower() in [t.lower() for t in transliterations]:
                            row = await db.fetchone(
                                "SELECT * FROM products WHERE name = ? COLLATE NOCASE LIMIT 1",
                                (eng_name,),
                            )
                            if row:
                                product = _row_to_product(row)
                                candidates.append(ProductCandidate(
                                    name=product.name,
                                    hindi_name=product.hindi_name,
                                    category=product.category
                                ))
        
        # Remove duplicates
        seen = set()
        unique_candidates = []
        for c in candidates:
            if c.name not in seen:
                seen.add(c.name)
                unique_candidates.append(c)
        
        if len(unique_candidates) >= 2:
            return ProductResolutionResult(
                status="AMBIGUOUS",
                product=None,
                candidates=unique_candidates,
                spoken_phrase=name
            )
        elif len(unique_candidates) == 1:
            # One alternative is known but another is not. Do not silently
            # resolve the whole phrase to the only known candidate.
            return ProductResolutionResult(
                status="AMBIGUOUS",
                product=None,
                candidates=unique_candidates,
                spoken_phrase=name
            )

    # Try partial/fuzzy matching for single product
    # Search for products where name contains the query or vice versa
    rows = await db.fetchall(
        """
        SELECT * FROM products
        WHERE name LIKE ? COLLATE NOCASE OR hindi_name LIKE ? COLLATE NOCASE
        LIMIT 10
        """,
        (f"%{name_lower}%", f"%{name_lower}%"),
    )
    
    candidates = [_row_to_product(row) for row in rows]
    
    if len(candidates) == 1:
        product = candidates[0]
        return ProductResolutionResult(
            status="FOUND",
            product=product,
            candidates=[],
            spoken_phrase=name
        )
    elif len(candidates) > 1:
        # Return ambiguous with candidates
        candidate_list = [
            ProductCandidate(
                name=p.name,
                hindi_name=p.hindi_name,
                category=p.category
            )
            for p in candidates
        ]
        return ProductResolutionResult(
            status="AMBIGUOUS",
            product=None,
            candidates=candidate_list,
            spoken_phrase=name
        )

    # Check for multiple product names in the text (e.g., "chawal aata")
    # Split by common separators and check each part
    parts = re.split(r'\s+(?:or|ya|and)\s+|\s+', name_lower)
    parts = [p.strip() for p in parts if len(p.strip()) >= 2]
    
    if len(parts) > 1:
        multi_candidates = []
        for part in parts:
            # Try exact match
            row = await db.fetchone(
                """
                SELECT * FROM products
                WHERE name = ? COLLATE NOCASE OR hindi_name = ? COLLATE NOCASE
                LIMIT 1
                """,
                (part, part),
            )
            if row:
                product = _row_to_product(row)
                if product not in multi_candidates:
                    multi_candidates.append(product)
            else:
                # Try transliteration
                for eng_name, transliterations in TRANSLITERATED_NAMES.items():
                    if part in [t.lower() for t in transliterations]:
                        row = await db.fetchone(
                            "SELECT * FROM products WHERE name = ? COLLATE NOCASE LIMIT 1",
                            (eng_name,),
                        )
                        if row:
                            product = _row_to_product(row)
                            if product not in multi_candidates:
                                multi_candidates.append(product)
        
        if len(multi_candidates) >= 2:
            candidate_list = [
                ProductCandidate(
                    name=p.name,
                    hindi_name=p.hindi_name,
                    category=p.category
                )
                for p in multi_candidates
            ]
            return ProductResolutionResult(
                status="AMBIGUOUS",
                product=None,
                candidates=candidate_list,
                spoken_phrase=name
            )
        elif len(multi_candidates) == 1:
            return ProductResolutionResult(
                status="FOUND",
                product=multi_candidates[0],
                candidates=[],
                spoken_phrase=name
            )

    # Check explicit alternatives in the original text
    if " or " in name_lower or " ya " in name_lower:
        # Split by "or" or "ya" and check each part
        parts = re.split(r'\s+(?:or|ya)\s+', name_lower)
        candidates = []
        for part in parts:
            part = part.strip()
            if len(part) >= 2:
                rows = await db.fetchall(
                    """
                    SELECT * FROM products
                    WHERE name LIKE ? COLLATE NOCASE OR hindi_name LIKE ? COLLATE NOCASE
                    LIMIT 5
                    """,
                    (f"%{part}%", f"%{part}%"),
                )
                for row in rows:
                    p = _row_to_product(row)
                    if p not in [c for c in candidates]:
                        candidates.append(ProductCandidate(
                            name=p.name,
                            hindi_name=p.hindi_name,
                            category=p.category
                        ))
        
        if len(candidates) >= 2:
            return ProductResolutionResult(
                status="AMBIGUOUS",
                product=None,
                candidates=candidates,
                spoken_phrase=name
            )
        elif len(candidates) == 1:
            product = await find_product_by_name(candidates[0].name)
            return ProductResolutionResult(
                status="FOUND",
                product=product,
                candidates=[],
                spoken_phrase=name
            )

    return ProductResolutionResult(
        status="NOT_FOUND",
        product=None,
        candidates=[],
        spoken_phrase=name
    )


async def find_product_by_id(product_id: int) -> Optional["Product"]:
    """Find product by ID."""
    db = get_database()
    row = await db.fetchone("SELECT * FROM products WHERE product_id = ?", (product_id,))
    if row:
        return _row_to_product(row)
    return None


async def get_all_products() -> list["Product"]:
    """Get all products ordered by name."""
    db = get_database()
    rows = await db.fetchall("SELECT * FROM products ORDER BY name COLLATE NOCASE")
    return [_row_to_product(row) for row in rows]


async def add_inventory(product_name: str, quantity: float, unit: str) -> "InventoryResult":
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

    result = await resolve_product_candidates(product_name)
    if result.status != "FOUND":
        return InventoryResult(
            success=False,
            error=f"Product '{product_name}' not found. Please add the product first.",
        )

    product = result.product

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


async def check_inventory(product_name: str) -> "InventoryResult":
    """
    Check current inventory for a product.

    Args:
        product_name: Product name (English or Hindi)

    Returns:
        InventoryResult with product info or error
    """
    result = await resolve_product_candidates(product_name)
    if result.status != "FOUND":
        return InventoryResult(
            success=False,
            error=f"Product '{product_name}' not found",
        )

    product = result.product

    return InventoryResult(
        success=True,
        product=product,
        message=f"{product.name}: {product.quantity} {product.unit} available",
    )


async def get_low_stock_products() -> list["Product"]:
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


async def validate_sale_quantity(product_name: str, quantity: float, unit: str) -> "InventoryResult":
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

    result = await resolve_product_candidates(product_name)
    if result.status != "FOUND":
        return InventoryResult(
            success=False,
            error=f"Product '{product_name}' not found",
        )

    product = result.product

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