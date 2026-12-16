"""Pydantic schemas for intent extraction."""

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class IntentType(str, Enum):
    """Supported intent types."""
    RECORD_SALE = "RECORD_SALE"
    ADD_STOCK = "ADD_STOCK"
    CHECK_STOCK = "CHECK_STOCK"
    LOW_STOCK = "LOW_STOCK"
    DAILY_SUMMARY = "DAILY_SUMMARY"
    PURCHASE_REMINDER = "PURCHASE_REMINDER"
    UNKNOWN = "UNKNOWN"


class ProductResolutionStatus(str, Enum):
    """Product resolution status."""
    FOUND = "FOUND"
    NOT_FOUND = "NOT_FOUND"
    AMBIGUOUS = "AMBIGUOUS"


class ProductCandidate(BaseModel):
    """A candidate product match."""
    model_config = ConfigDict(extra="forbid")
    
    name: str
    hindi_name: str | None = None
    category: str | None = None


class Product(BaseModel):
    """Product information for resolution results."""
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)
    
    product_id: int
    name: str
    hindi_name: str | None = None
    category: str | None = None
    quantity: float
    unit: str
    low_stock_threshold: float
    selling_price: float
    created_at: str
    updated_at: str
    
    @property
    def is_low_stock(self) -> bool:
        """Check if product is at or below low stock threshold."""
        return self.quantity <= self.low_stock_threshold


class ProductResolutionResult(BaseModel):
    """Result of product resolution with ambiguity information."""
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)
    
    status: Literal["FOUND", "NOT_FOUND", "AMBIGUOUS"]
    product: Optional["Product"] = None
    candidates: list["ProductCandidate"] = Field(default_factory=list)
    spoken_phrase: str = ""


class ExtractedIntent(BaseModel):
    """
    Structured intent extracted from user message.
    
    Both LLM and rule engine must return this schema.
    """
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)
    
    intent: IntentType
    product_name: str | None = None
    quantity: float | None = None
    unit: str | None = None
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    missing_fields: list[str] = Field(default_factory=list)
    clarification: str | None = None
    extraction_method: Literal["llm", "rules", "llm+rules", "none"] = "none"
    spoken_product_name: str | None = None  # Original spoken form
    product_resolution: Optional["ProductResolutionResult"] = None  # Detailed resolution info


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