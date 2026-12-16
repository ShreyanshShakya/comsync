"""Reminders endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.api.dependencies import get_db
from backend.api.schemas import (
    ReminderCreateRequest,
    ReminderResponse,
    RemindersResponse,
)
from backend.database.db import Database
from backend.services.reminders import (
    create_purchase_reminder,
    get_all_reminders,
    get_pending_reminders,
)

router = APIRouter()


@router.get(
    "/reminders",
    response_model=RemindersResponse,
    summary="Get all reminders",
    description="Retrieve all purchase reminders"
)
async def get_reminders(
    pending_only: bool = Query(False, description="Return only pending reminders"),
    db: Database = Depends(get_db)
):
    """
    Get purchase reminders.
    
    Optional query parameter `pending_only` to filter only pending reminders.
    """
    if pending_only:
        reminders = await get_pending_reminders()
    else:
        reminders = await get_all_reminders()
    
    reminder_responses = [
        ReminderResponse(
            id=r.reminder_id,
            product_id=r.product_id,
            product_name=r.product_name,
            requested_quantity=r.requested_quantity,
            status=r.status,
            created_at=r.created_at
        )
        for r in reminders
    ]
    
    return RemindersResponse(
        success=True,
        data=reminder_responses,
        count=len(reminder_responses)
    )


@router.post(
    "/reminders",
    response_model=RemindersResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create purchase reminder",
    description="Create a new purchase reminder for a product"
)
async def create_reminder(
    request: ReminderCreateRequest,
    db: Database = Depends(get_db)
):
    """
    Create a new purchase reminder.
    
    Requires product_name and quantity. Validates product exists and quantity is positive.
    """
    from backend.services.reminders import ReminderResult
    
    result: ReminderResult = await create_purchase_reminder(
        product_name=request.product_name,
        quantity=request.quantity
    )
    
    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.error or "Failed to create reminder"
        )
    
    reminder_response = ReminderResponse(
        id=result.reminder.reminder_id,
        product_id=result.reminder.product_id,
        product_name=result.reminder.product_name,
        requested_quantity=result.reminder.requested_quantity,
        status=result.reminder.status,
        created_at=result.reminder.created_at
    )
    
    return RemindersResponse(
        success=True,
        data=[reminder_response],
        count=1
    )