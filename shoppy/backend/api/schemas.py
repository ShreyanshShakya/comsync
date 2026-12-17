"""API request and response schemas."""

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    """Health check response."""

    model_config = ConfigDict(extra="forbid")

    status: str
    service: str
    database: str


class ChatRequest(BaseModel):
    """Chat endpoint request."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(..., min_length=1, max_length=500, description="User message")
    request_id: str | None = Field(default=None, min_length=1, max_length=100)


class ChatResponseData(BaseModel):
    """Chat response data payload."""

    model_config = ConfigDict(extra="forbid")

    product: str | None = None
    quantity: float | None = None
    unit: str | None = None
    transaction_id: int | None = None
    total_amount: float | None = None
    remaining_quantity: float | None = None
    reminder_id: int | None = None
    reminder_status: str | None = None
    products: list | None = None
    total_sales: float | None = None
    total_transactions: int | None = None
    date: str | None = None


class ChatResponse(BaseModel):
    """Chat endpoint response."""

    model_config = ConfigDict(extra="forbid")

    success: bool
    message: str
    intent: str
    data: ChatResponseData | None = None
    requires_clarification: bool = False
    clarification: str | None = None


class APIError(BaseModel):
    """Standard API error response."""

    model_config = ConfigDict(extra="forbid")

    success: bool = False
    message: str
    error: dict | None = None


class ProductResponse(BaseModel):
    """Product response."""

    model_config = ConfigDict(extra="forbid")

    id: int
    name: str
    hindi_name: str | None = None
    quantity: float
    unit: str
    low_stock_threshold: float
    price: float


class InventoryResponse(BaseModel):
    """Inventory list response."""

    model_config = ConfigDict(extra="forbid")

    success: bool
    data: list[ProductResponse]
    count: int


class TransactionResponse(BaseModel):
    """Transaction response."""

    model_config = ConfigDict(extra="forbid")

    success: bool
    data: list
    count: int


class AnalyticsResponse(BaseModel):
    """Daily analytics response."""

    model_config = ConfigDict(extra="forbid")

    success: bool
    data: dict


class ReminderCreateRequest(BaseModel):
    """Create reminder request."""

    model_config = ConfigDict(extra="forbid")

    product_name: str = Field(..., min_length=1, max_length=100)
    quantity: float = Field(..., gt=0)


class ReminderResponse(BaseModel):
    """Reminder response."""

    model_config = ConfigDict(extra="forbid")

    id: int
    product_id: int
    product_name: str
    requested_quantity: float
    status: str
    created_at: str


class RemindersResponse(BaseModel):
    """Reminders list response."""

    model_config = ConfigDict(extra="forbid")

    success: bool
    data: list[ReminderResponse]
    count: int
