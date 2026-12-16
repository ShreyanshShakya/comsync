"""Health check endpoint."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.dependencies import get_db
from backend.api.schemas import HealthResponse
from backend.database.db import Database

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    description="Check if the API and database are operational"
)
async def health_check(db: Annotated[Database, Depends(get_db)]):
    """
    Health check endpoint.
    
    Returns service status and database connectivity.
    """
    try:
        # Verify database connectivity
        await db.fetchone("SELECT 1")
        db_status = "connected"
    except aiosqlite.Error:
        db_status = "disconnected"
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable"
        )
    
    return HealthResponse(
        status="ok",
        service="shoppy-api",
        database=db_status
    )