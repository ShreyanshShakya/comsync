"""Pydantic schemas for intent extraction."""

from enum import Enum
from typing import Optional, Literal
from pydantic import BaseModel, Field, field_validator, ConfigDict


class IntentType(str, Enum):
    """Supported intent types."""
    RECORD_SALE = "RECORD_SALE"
    ADD_STOCK = "ADD_STOCK"
    CHECK_STOCK = "CHECK_STOCK"
    LOW_STOCK = "LOW_STOCK"
    DAILY_SUMMARY = "DAILY_SUMMARY"
    PURCHASE_REMINDER = "PURCHASE_REMINDER"
    UNKNOWN = "UNKNOWN"


class ExtractedIntent(BaseModel):
    """
    Structured intent extracted from user message.
    
    Both LLM and rule engine must return this schema.
    """
    model_config = ConfigDict(extra="forbid")
    
    intent: IntentType
    product_name: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    missing_fields: list[str] = Field(default_factory=list)
    clarification: Optional[str] = None
    extraction_method: Literal["llm", "rules", "llm+rules", "none"] = "none"
    spoken_product_name: Optional[str] = None  # Original spoken form

    @field_validator('quantity')
    @classmethod
    def validate_quantity(cls, v):
        if v is not None and v <= 0:
            raise ValueError("Quantity must be positive")
        return v

    @field_validator('confidence')
    @classmethod
    def validate_confidence(cls, v):
        if not 0.0 <= v <= 1.0:
            raise ValueError("Confidence must be between 0 and 1")
        return v


# Required fields per intent type
REQUIRED_FIELDS = {
    IntentType.RECORD_SALE: ["product_name", "quantity", "unit"],
    IntentType.ADD_STOCK: ["product_name", "quantity", "unit"],
    IntentType.CHECK_STOCK: ["product_name"],
    IntentType.LOW_STOCK: [],
    IntentType.DAILY_SUMMARY: [],
    IntentType.PURCHASE_REMINDER: ["product_name", "quantity"],
    IntentType.UNKNOWN: [],
}