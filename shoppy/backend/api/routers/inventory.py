"""Inventory endpoints."""

from fastapi import APIRouter, Depends

from backend.api.dependencies import get_db
from backend.api.schemas import InventoryResponse, ProductResponse
from backend.database.db import Database
from backend.services.inventory import (
    get_all_products,
    get_low_stock_products,
)

router = APIRouter()


@router.get(
    "/inventory",
    response_model=InventoryResponse,
    summary="Get all products",
    description="Retrieve all products with current stock levels"
)
async def get_inventory(
    db: Database = Depends(get_db)
):
    """
    Get all products with their current inventory.
    
    Returns a list of all products with quantity, unit, and low stock threshold.
    """
    products = await get_all_products()
    
    product_responses = [
        ProductResponse(
            id=p.product_id,
            name=p.name,
            hindi_name=p.hindi_name,
            quantity=p.quantity,
            unit=p.unit,
            low_stock_threshold=p.low_stock_threshold,
            price=p.selling_price
        )
        for p in products
    ]
    
    return InventoryResponse(
        success=True,
        data=product_responses,
        count=len(product_responses)
    )


@router.get(
    "/inventory/low-stock",
    response_model=InventoryResponse,
    summary="Get low stock products",
    description="Retrieve products at or below their low stock threshold"
)
async def get_low_stock(
    db: Database = Depends(get_db)
):
    """
    Get products that are at or below their low stock threshold.
    
    Returns products ordered by urgency (lowest stock ratio first).
    """
    products = await get_low_stock_products()
    
    product_responses = [
        ProductResponse(
            id=p.product_id,
            name=p.name,
            hindi_name=p.hindi_name,
            quantity=p.quantity,
            unit=p.unit,
            low_stock_threshold=p.low_stock_threshold,
            price=p.selling_price
        )
        for p in products
    ]
    
    return InventoryResponse(
        success=True,
        data=product_responses,
        count=len(product_responses)
    )