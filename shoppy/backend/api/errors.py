"""API error handling and custom exceptions."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from backend.api.schemas import APIError

logger = logging.getLogger(__name__)


class ShoppyException(Exception):
    """Base exception for Shoppy API errors."""

    def __init__(
        self, message: str, code: str = "INTERNAL_ERROR", details: dict | None = None
    ):
        self.message = message
        self.code = code
        self.details = details
        super().__init__(message)


class DatabaseUnavailableError(ShoppyException):
    """Database connection failed."""

    def __init__(
        self, message: str = "Database unavailable", details: dict | None = None
    ):
        super().__init__(message, "DATABASE_UNAVAILABLE", details)


class ProductNotFoundError(ShoppyException):
    """Product not found."""

    def __init__(self, product_name: str, details: dict | None = None):
        super().__init__(
            f"Product '{product_name}' not found", "PRODUCT_NOT_FOUND", details
        )


class InsufficientStockError(ShoppyException):
    """Insufficient inventory for sale."""

    def __init__(
        self,
        available_qty: float,
        unit: str,
        requested_qty: float,
        details: dict | None = None,
    ):
        super().__init__(
            f"Insufficient stock: only {available_qty} {unit} available, requested {requested_qty} {unit}",
            "INSUFFICIENT_STOCK",
            details,
        )


class AmbiguousProductError(ShoppyException):
    """Multiple products matched the query."""

    def __init__(self, candidates: list[str], details: dict | None = None):
        super().__init__(
            f"Ambiguous product: {', '.join(candidates)}. Which product did you mean?",
            "AMBIGUOUS_PRODUCT",
            details,
        )


class InvalidQuantityError(ShoppyException):
    """Invalid quantity provided."""

    def __init__(self, message: str = "Invalid quantity", details: dict | None = None):
        super().__init__(message, "INVALID_QUANTITY", details)


class UnitMismatchError(ShoppyException):
    """Unit mismatch for product."""

    def __init__(
        self, product_unit: str, requested_unit: str, details: dict | None = None
    ):
        super().__init__(
            f"Unit mismatch: product uses '{product_unit}', got '{requested_unit}'",
            "UNIT_MISMATCH",
            details,
        )


class UnknownIntentError(ShoppyException):
    """Could not determine intent from message."""

    def __init__(
        self,
        message: str = "Could not understand the request",
        details: dict | None = None,
    ):
        super().__init__(message, "UNKNOWN_INTENT", details)


def create_error_response(
    status_code: int, message: str, code: str = "ERROR", details: dict | None = None
) -> JSONResponse:
    """Create standardized error response."""
    return JSONResponse(
        status_code=status_code,
        content=APIError(
            success=False, message=message, error={"code": code, "details": details}
        ).model_dump(),
    )


def register_error_handlers(app: FastAPI) -> None:
    """Register all error handlers for the FastAPI app."""

    @app.exception_handler(ShoppyException)
    async def shoppy_exception_handler(request: Request, exc: ShoppyException):
        logger.warning(f"ShoppyException: {exc.code} - {exc.message}")
        status_code = {
            "DATABASE_UNAVAILABLE": status.HTTP_503_SERVICE_UNAVAILABLE,
            "PRODUCT_NOT_FOUND": status.HTTP_404_NOT_FOUND,
            "INSUFFICIENT_STOCK": status.HTTP_200_OK,  # Business logic outcome
            "AMBIGUOUS_PRODUCT": status.HTTP_200_OK,  # Business logic outcome
            "INVALID_QUANTITY": status.HTTP_400_BAD_REQUEST,
            "UNIT_MISMATCH": status.HTTP_400_BAD_REQUEST,
            "UNKNOWN_INTENT": status.HTTP_200_OK,  # Business logic outcome
        }.get(exc.code, status.HTTP_500_INTERNAL_SERVER_ERROR)

        return create_error_response(
            status_code=status_code,
            message=exc.message,
            code=exc.code,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        logger.warning(f"Validation error: {exc.errors()}")
        return create_error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            message="Invalid request data",
            code="VALIDATION_ERROR",
            details={"errors": exc.errors()},
        )

    @app.exception_handler(ValidationError)
    async def pydantic_validation_exception_handler(
        request: Request, exc: ValidationError
    ):
        logger.warning(f"Pydantic validation error: {exc.errors()}")
        return create_error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            message="Invalid data format",
            code="VALIDATION_ERROR",
            details={"errors": exc.errors()},
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        logger.exception(f"Unexpected error: {type(exc).__name__}: {exc}")
        return create_error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Internal server error",
            code="INTERNAL_ERROR",
        )
