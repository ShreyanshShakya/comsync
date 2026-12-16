"""Purchase reminders service tests."""

import pytest
from backend.database.db import Database, close_database, settings
from backend.services.reminders import (
    create_purchase_reminder,
    get_pending_reminders,
    get_all_reminders,
    update_reminder_status,
)
from backend.database.seed import seed_demo_data


class TestCreateReminder:
    """Test creating purchase reminders."""

    @pytest.mark.asyncio
    async def test_create_purchase_reminder(self, seeded_db):
        """Test creating a purchase reminder."""
        result = await create_purchase_reminder("Rice", 50)

        assert result.success
        assert result.reminder is not None
        assert result.reminder.product_name == "Rice"
        assert result.reminder.requested_quantity == 50
        assert result.reminder.status == "PENDING"
        assert result.reminder.reminder_id > 0

    @pytest.mark.asyncio
    async def test_create_reminder_by_hindi_name(self, seeded_db):
        """Test creating reminder using Hindi product name."""
        result = await create_purchase_reminder("चावल", 30)

        assert result.success
        assert result.reminder.product_name == "Rice"

    @pytest.mark.asyncio
    async def test_create_reminder_rejects_negative_quantity(self, seeded_db):
        """Test that negative quantity is rejected."""
        result = await create_purchase_reminder("Rice", -10)
        assert not result.success
        assert "positive" in result.error.lower()

    @pytest.mark.asyncio
    async def test_create_reminder_rejects_zero_quantity(self, seeded_db):
        """Test that zero quantity is rejected."""
        result = await create_purchase_reminder("Rice", 0)
        assert not result.success

    @pytest.mark.asyncio
    async def test_create_reminder_rejects_unknown_product(self, seeded_db):
        """Test that unknown product is rejected."""
        result = await create_purchase_reminder("UnknownProduct", 10)
        assert not result.success
        assert "not found" in result.error.lower()

    @pytest.mark.asyncio
    async def test_create_reminder_does_not_change_inventory(self, seeded_db):
        """Test that creating reminder doesn't change inventory."""
        from backend.services.inventory import find_product_by_name

        product = await find_product_by_name("Rice")
        initial_qty = product.quantity

        await create_purchase_reminder("Rice", 100)

        product_after = await find_product_by_name("Rice")
        assert product_after.quantity == initial_qty


class TestGetReminders:
    """Test retrieving reminders."""

    @pytest.mark.asyncio
    async def test_get_pending_reminders(self, seeded_db):
        """Test getting pending reminders."""
        await create_purchase_reminder("Rice", 50)
        await create_purchase_reminder("Aata", 20)

        pending = await get_pending_reminders()
        assert len(pending) >= 2

        rice_reminders = [r for r in pending if r.product_name == "Rice"]
        assert len(rice_reminders) >= 1
        assert all(r.status == "PENDING" for r in pending)

    @pytest.mark.asyncio
    async def test_get_all_reminders(self, seeded_db):
        """Test getting all reminders."""
        await create_purchase_reminder("Rice", 50)
        await create_purchase_reminder("Aata", 20)

        all_reminders = await get_all_reminders()
        assert len(all_reminders) >= 2

    @pytest.mark.asyncio
    async def test_pending_reminders_ordered_by_date(self, seeded_db):
        """Test that pending reminders are ordered by creation date."""
        await create_purchase_reminder("Rice", 50)
        await create_purchase_reminder("Aata", 20)

        pending = await get_pending_reminders()
        # Should be ordered by created_at ASC
        assert pending[0].created_at <= pending[1].created_at


class TestUpdateReminderStatus:
    """Test updating reminder status."""

    @pytest.mark.asyncio
    async def test_update_reminder_status(self, seeded_db):
        """Test updating reminder status."""
        result = await create_purchase_reminder("Rice", 50)
        reminder_id = result.reminder.reminder_id

        update_result = await update_reminder_status(reminder_id, "COMPLETED")

        assert update_result.success
        assert update_result.reminder.status == "COMPLETED"

    @pytest.mark.asyncio
    async def test_update_reminder_status_cancelled(self, seeded_db):
        """Test cancelling a reminder."""
        result = await create_purchase_reminder("Rice", 50)
        reminder_id = result.reminder.reminder_id

        update_result = await update_reminder_status(reminder_id, "CANCELLED")

        assert update_result.success
        assert update_result.reminder.status == "CANCELLED"

    @pytest.mark.asyncio
    async def test_update_reminder_status_invalid(self, seeded_db):
        """Test that invalid status is rejected."""
        result = await create_purchase_reminder("Rice", 50)
        reminder_id = result.reminder.reminder_id

        update_result = await update_reminder_status(reminder_id, "INVALID")

        assert not update_result.success
        assert "invalid" in update_result.error.lower()

    @pytest.mark.asyncio
    async def test_update_nonexistent_reminder(self, seeded_db):
        """Test updating non-existent reminder."""
        update_result = await update_reminder_status(9999, "COMPLETED")

        assert not update_result.success
        assert "not found" in update_result.error.lower()