"""Chat endpoint - connects voice/text interface to extraction engine and business services."""

from fastapi import APIRouter, Depends

from backend.agent.extractor import extract_intent
from backend.agent.schemas import ExtractedIntent, IntentType
from backend.api.dependencies import get_db
from backend.api.schemas import ChatRequest, ChatResponse, ChatResponseData
from backend.database.db import Database
from backend.services.analytics import get_daily_summary
from backend.services.inventory import (
    add_inventory,
    check_inventory,
)
from backend.services.reminders import create_purchase_reminder
from backend.services.transactions import record_sale

router = APIRouter()


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Process natural language message",
    description="Main endpoint for processing user messages through the intent extraction and business service pipeline"
)
async def chat(
    request: ChatRequest,
    db: Database = Depends(get_db)
):
    """
    Process a natural language message and execute the corresponding business operation.
    
    Pipeline:
    1. Extract intent from message using LLM + rule-based extractor
    2. Validate extraction result
    3. Check for missing fields or ambiguities
    4. Dispatch to appropriate business service
    5. Return structured response with actual service result
    """
    # Step 1: Extract intent
    extracted = await extract_intent(request.message)
    
    # Step 2: Check if clarification is needed
    if extracted.clarification or extracted.missing_fields:
        return ChatResponse(
            success=False,
            message=extracted.clarification or "Missing required information",
            intent=extracted.intent.value,
            data=None,
            requires_clarification=True,
            clarification=extracted.clarification
        )
    
    # Step 3: Check for UNKNOWN intent
    if extracted.intent == IntentType.UNKNOWN:
        return ChatResponse(
            success=False,
            message="I didn't understand that. Please try commands like 'sell 5 kg rice', 'add 10 kg aata', 'how much rice left', 'low stock products', 'today sales', or 'remind me to order 10 kg aata'.",
            intent=extracted.intent.value,
            data=None,
            requires_clarification=True,
            clarification="Unknown command"
        )
    
    # Step 4: Dispatch to appropriate business service
    try:
        if extracted.intent == IntentType.RECORD_SALE:
            return await _handle_record_sale(extracted)
        elif extracted.intent == IntentType.ADD_STOCK:
            return await _handle_add_stock(extracted)
        elif extracted.intent == IntentType.CHECK_STOCK:
            return await _handle_check_stock(extracted)
        elif extracted.intent == IntentType.LOW_STOCK:
            return await _handle_low_stock()
        elif extracted.intent == IntentType.DAILY_SUMMARY:
            return await _handle_daily_summary()
        elif extracted.intent == IntentType.PURCHASE_REMINDER:
            return await _handle_purchase_reminder(extracted)
        else:
            return ChatResponse(
                success=False,
                message=f"Unsupported intent: {extracted.intent.value}",
                intent=extracted.intent.value,
                data=None,
                requires_clarification=True,
                clarification="Unsupported operation"
            )
    except Exception as e:
        # Log the error but return a user-friendly message
        import logging
        logging.getLogger(__name__).exception(f"Error processing intent {extracted.intent}: {e}")
        return ChatResponse(
            success=False,
            message="An error occurred while processing your request. Please try again.",
            intent=extracted.intent.value,
            data=None,
            requires_clarification=False,
            clarification=None
        )


async def _handle_record_sale(extracted: ExtractedIntent) -> ChatResponse:
    """Handle RECORD_SALE intent."""
    from backend.services.transactions import SaleResult
    
    # Validate required fields
    if not extracted.product_name or extracted.quantity is None or not extracted.unit:
        return ChatResponse(
            success=False,
            message="Missing required fields for sale",
            intent=IntentType.RECORD_SALE.value,
            data=None,
            requires_clarification=True,
            clarification="Product, quantity, and unit are required for sales"
        )
    
    # Execute sale through transaction service
    result: SaleResult = await record_sale(
        product_name=extracted.product_name,
        quantity=extracted.quantity,
        unit=extracted.unit
    )
    
    if not result.success:
        return ChatResponse(
            success=False,
            message=result.error or "Sale failed",
            intent=IntentType.RECORD_SALE.value,
            data=ChatResponseData(
                product=extracted.product_name,
                quantity=extracted.quantity,
                unit=extracted.unit
            ),
            requires_clarification=False,
            clarification=result.error
        )
    
    return ChatResponse(
        success=True,
        message=result.message,
        intent=IntentType.RECORD_SALE.value,
        data=ChatResponseData(
            product=extracted.product_name,
            quantity=extracted.quantity,
            unit=extracted.unit,
            transaction_id=result.transaction.transaction_id if result.transaction else None,
            total_amount=result.transaction.total_amount if result.transaction else None,
            remaining_quantity=result.product.quantity if result.product else None
        ),
        requires_clarification=False,
        clarification=None
    )


async def _handle_add_stock(extracted: ExtractedIntent) -> ChatResponse:
    """Handle ADD_STOCK intent."""
    from backend.services.inventory import InventoryResult
    
    # Validate required fields
    if not extracted.product_name or extracted.quantity is None or not extracted.unit:
        return ChatResponse(
            success=False,
            message="Missing required fields for restock",
            intent=IntentType.ADD_STOCK.value,
            data=None,
            requires_clarification=True,
            clarification="Product, quantity, and unit are required for restocking"
        )
    
    # Execute restock through inventory service
    result: InventoryResult = await add_inventory(
        product_name=extracted.product_name,
        quantity=extracted.quantity,
        unit=extracted.unit
    )
    
    if not result.success:
        return ChatResponse(
            success=False,
            message=result.error or "Restock failed",
            intent=IntentType.ADD_STOCK.value,
            data=ChatResponseData(
                product=extracted.product_name,
                quantity=extracted.quantity,
                unit=extracted.unit
            ),
            requires_clarification=False,
            clarification=result.error
        )
    
    return ChatResponse(
        success=True,
        message=result.message,
        intent=IntentType.ADD_STOCK.value,
        data=ChatResponseData(
            product=extracted.product_name,
            quantity=extracted.quantity,
            unit=extracted.unit,
            remaining_quantity=result.product.quantity if result.product else None
        ),
        requires_clarification=False,
        clarification=None
    )


async def _handle_check_stock(extracted: ExtractedIntent) -> ChatResponse:
    """Handle CHECK_STOCK intent."""
    from backend.services.inventory import InventoryResult
    
    if not extracted.product_name:
        return ChatResponse(
            success=False,
            message="Product name is required to check stock",
            intent=IntentType.CHECK_STOCK.value,
            data=None,
            requires_clarification=True,
            clarification="Please specify which product to check"
        )
    
    result: InventoryResult = await check_inventory(extracted.product_name)
    
    if not result.success:
        return ChatResponse(
            success=False,
            message=result.error or "Stock check failed",
            intent=IntentType.CHECK_STOCK.value,
            data=ChatResponseData(product=extracted.product_name),
            requires_clarification=False,
            clarification=result.error
        )
    
    return ChatResponse(
        success=True,
        message=result.message,
        intent=IntentType.CHECK_STOCK.value,
        data=ChatResponseData(
            product=extracted.product_name,
            quantity=result.product.quantity if result.product else None,
            unit=result.product.unit if result.product else None
        ),
        requires_clarification=False,
        clarification=None
    )


async def _handle_low_stock() -> ChatResponse:
    """Handle LOW_STOCK intent."""
    from backend.services.inventory import Product, get_low_stock_products
    
    products: list[Product] = await get_low_stock_products()
    
    if not products:
        return ChatResponse(
            success=True,
            message="All products are well stocked.",
            intent=IntentType.LOW_STOCK.value,
            data=ChatResponseData(products=[]),
            requires_clarification=False,
            clarification=None
        )
    
    product_list = [
        f"{p.name}: {p.quantity} {p.unit} (threshold: {p.low_stock_threshold} {p.unit})"
        for p in products
    ]
    
    return ChatResponse(
        success=True,
        message=f"Low stock products: {'; '.join(product_list)}",
        intent=IntentType.LOW_STOCK.value,
        data=ChatResponseData(
            products=[
                {
                    "name": p.name,
                    "quantity": p.quantity,
                    "unit": p.unit,
                    "threshold": p.low_stock_threshold
                }
                for p in products
            ]
        ),
        requires_clarification=False,
        clarification=None
    )


async def _handle_daily_summary() -> ChatResponse:
    """Handle DAILY_SUMMARY intent."""
    from backend.services.analytics import DailySummary
    
    summary: DailySummary = await get_daily_summary()
    
    return ChatResponse(
        success=True,
        message=(
            f"Today's summary: ₹{summary.total_sales_amount:.2f} total sales, "
            f"{summary.total_transactions} transactions, "
            f"{summary.total_quantity_sold:.2f} total quantity sold."
        ),
        intent=IntentType.DAILY_SUMMARY.value,
        data=ChatResponseData(
            total_sales=summary.total_sales_amount,
            total_transactions=summary.total_transactions,
            date=summary.date
        ),
        requires_clarification=False,
        clarification=None
    )


async def _handle_purchase_reminder(extracted: ExtractedIntent) -> ChatResponse:
    """Handle PURCHASE_REMINDER intent."""
    from backend.services.reminders import ReminderResult
    
    # Validate required fields
    if not extracted.product_name or extracted.quantity is None:
        return ChatResponse(
            success=False,
            message="Product name and quantity are required for reminder",
            intent=IntentType.PURCHASE_REMINDER.value,
            data=None,
            requires_clarification=True,
            clarification="Product name and quantity are required for reminder"
        )
    
    result: ReminderResult = await create_purchase_reminder(
        product_name=extracted.product_name,
        quantity=extracted.quantity
    )
    
    if not result.success:
        return ChatResponse(
            success=False,
            message=result.error or "Failed to create reminder",
            intent=IntentType.PURCHASE_REMINDER.value,
            data=ChatResponseData(
                product=extracted.product_name,
                quantity=extracted.quantity
            ),
            requires_clarification=False,
            clarification=result.error
        )
    
    return ChatResponse(
        success=True,
        message=result.message,
        intent=IntentType.PURCHASE_REMINDER.value,
        data=ChatResponseData(
            product=extracted.product_name,
            quantity=extracted.quantity,
            reminder_id=result.reminder.reminder_id if result.reminder else None,
            reminder_status=result.reminder.status if result.reminder else None
        ),
        requires_clarification=False,
        clarification=None
    )