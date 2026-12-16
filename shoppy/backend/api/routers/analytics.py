"""Analytics endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, Query

from backend.api.dependencies import get_db
from backend.api.schemas import AnalyticsResponse
from backend.database.db import Database
from backend.services.analytics import get_daily_summary

router = APIRouter()


@router.get(
    "/analytics/daily",
    response_model=AnalyticsResponse,
    summary="Get daily sales summary",
    description="Retrieve daily sales analytics for a specific date"
)
async def get_daily_analytics(
    date_param: date | None = Query(None, alias="date", description="Date to summarize (defaults to today in app timezone)"),
    db: Database = Depends(get_db)
):
    """
    Get daily sales summary.
    
    Returns total sales, transaction count, and product breakdown for the specified date.
    Date defaults to today in the configured timezone (Asia/Kolkata).
    """
    summary = await get_daily_summary(target_date=date_param)
    
    return AnalyticsResponse(
        success=True,
        data=summary.to_dict()
    )