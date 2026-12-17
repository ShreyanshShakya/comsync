"""Analytics endpoints."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from backend.api.schemas import AnalyticsResponse
from backend.services.analytics import get_daily_summary

router = APIRouter()


@router.get(
    "/analytics/daily",
    response_model=AnalyticsResponse,
    summary="Get daily sales summary",
    description="Retrieve daily sales analytics for a specific date",
)
async def get_daily_analytics(
    date_param: Annotated[
        date | None,
        Query(
            alias="date",
            description="Date to summarize (defaults to today in app timezone)",
        ),
    ] = None,
):
    """
    Get daily sales summary.

    Returns total sales, transaction count, and product breakdown for the specified date.
    Date defaults to today in the configured timezone (Asia/Kolkata).
    """
    summary = await get_daily_summary(target_date=date_param)

    return AnalyticsResponse(success=True, data=summary.to_dict())
