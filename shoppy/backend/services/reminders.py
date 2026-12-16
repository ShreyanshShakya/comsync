"""Purchase reminders service."""

from dataclasses import dataclass
from typing import Optional
from datetime import datetime
from zoneinfo import ZoneInfo

from backend.database.db import get_database
from backend.services.inventory import find_product_by_name, Product
from backend.config import settings


@dataclass
class PurchaseReminder:
    """Purchase reminder data class."""
    reminder_id: int
    product_id: int
    product_name: str
    requested_quantity: float
    status: str  # PENDING, COMPLETED, CANCELLED
    created_at: str

    def to_dict(self) -> dict:
        return {
            "reminder_id": self.reminder_id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "requested_quantity": self.requested_quantity,
            "status": self.status,
            "created_at": self.created_at,
        }


@dataclass
class ReminderResult:
    """Result of a reminder operation."""
    success: bool
    reminder: Optional[PurchaseReminder] = None
    message: str = ""
    error: Optional[str] = None


def _row_to_reminder(row, product_name: str) -> PurchaseReminder:
    """Convert database row to PurchaseReminder."""
    return PurchaseReminder(
        reminder_id=row["reminder_id"],
        product_id=row["product_id"],
        product_name=product_name,
        requested_quantity=row["requested_quantity"],
        status=row["status"],
        created_at=row["created_at"],
    )


async def create_purchase_reminder(product_name: str, quantity: float) -> ReminderResult:
    """
    Create a purchase reminder for a product.

    Args:
        product_name: Product name (English or Hindi)
        quantity: Quantity to purchase (must be positive)

    Returns:
        ReminderResult with reminder details or error
    """
    if quantity <= 0:
        return ReminderResult(
            success=False,
            error="Quantity must be positive",
        )

    product = await find_product_by_name(product_name)
    if not product:
        return ReminderResult(
            success=False,
            error=f"Product '{product_name}' not found",
        )

    db = get_database()
    tz = ZoneInfo(settings.timezone)
    created_at = datetime.now(tz).isoformat()

    cursor = await db.execute(
        """
        INSERT INTO purchase_reminders (product_id, requested_quantity, status, created_at)
        VALUES (?, ?, 'PENDING', ?)
        """,
        (product.product_id, quantity, created_at),
    )
    reminder_id = cursor.lastrowid

    row = await db.fetchone(
        "SELECT * FROM purchase_reminders WHERE reminder_id = ?",
        (reminder_id,),
    )

    reminder = _row_to_reminder(row, product.name)

    return ReminderResult(
        success=True,
        reminder=reminder,
        message=f"Purchase reminder created: {quantity} {product.unit} of {product.name}",
    )


async def get_pending_reminders() -> list[PurchaseReminder]:
    """Get all pending purchase reminders."""
    db = get_database()
    rows = await db.fetchall(
        """
        SELECT r.*, p.name as product_name
        FROM purchase_reminders r
        JOIN products p ON r.product_id = p.product_id
        WHERE r.status = 'PENDING'
        ORDER BY r.created_at ASC
        """
    )
    return [_row_to_reminder(row, row["product_name"]) for row in rows]


async def get_all_reminders() -> list[PurchaseReminder]:
    """Get all purchase reminders."""
    db = get_database()
    rows = await db.fetchall(
        """
        SELECT r.*, p.name as product_name
        FROM purchase_reminders r
        JOIN products p ON r.product_id = p.product_id
        ORDER BY r.created_at DESC
        """
    )
    return [_row_to_reminder(row, row["product_name"]) for row in rows]


async def update_reminder_status(reminder_id: int, status: str) -> ReminderResult:
    """
    Update reminder status.

    Args:
        reminder_id: Reminder ID
        status: New status (PENDING, COMPLETED, CANCELLED)

    Returns:
        ReminderResult with updated reminder or error
    """
    valid_statuses = {"PENDING", "COMPLETED", "CANCELLED"}
    if status not in valid_statuses:
        return ReminderResult(
            success=False,
            error=f"Invalid status: {status}. Must be one of {valid_statuses}",
        )

    db = get_database()

    row = await db.fetchone(
        "SELECT * FROM purchase_reminders WHERE reminder_id = ?",
        (reminder_id,),
    )
    if not row:
        return ReminderResult(
            success=False,
            error=f"Reminder {reminder_id} not found",
        )

    await db.execute(
        "UPDATE purchase_reminders SET status = ? WHERE reminder_id = ?",
        (status, reminder_id),
    )

    updated_row = await db.fetchone(
        """
        SELECT r.*, p.name as product_name
        FROM purchase_reminders r
        JOIN products p ON r.product_id = p.product_id
        WHERE r.reminder_id = ?
        """,
        (reminder_id,),
    )

    reminder = _row_to_reminder(updated_row, updated_row["product_name"])

    return ReminderResult(
        success=True,
        reminder=reminder,
        message=f"Reminder {reminder_id} status updated to {status}",
    )