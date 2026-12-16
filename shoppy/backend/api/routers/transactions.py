"""Transactions endpoints."""

from fastapi import APIRouter, Depends, Query

from backend.api.dependencies import get_db
from backend.api.schemas import TransactionResponse
from backend.database.db import Database
from backend.services.transactions import (
    get_recent_transactions,
)

router = APIRouter()


@router.get(
    "/transactions",
    response_model=TransactionResponse,
    summary="Get recent transactions",
    description="Retrieve recent transaction history with optional limit"
)
async def get_transactions(
    limit: int = Query(50, ge=1, le=500, description="Maximum number of transactions to return"),
    db: Database = Depends(get_db)
):
    """
    Get recent transactions.
    
    Supports optional limit parameter (default 50, max 500).
    Returns transactions ordered by timestamp descending.
    """
    transactions = await get_recent_transactions(limit=limit)
    
    transaction_data = [t.to_dict() for t in transactions]
    
    return TransactionResponse(
        success=True,
        data=transaction_data,
        count=len(transaction_data)
    )