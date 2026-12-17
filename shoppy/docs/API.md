# Shoppy API Reference

Base URL for the local development server: `http://127.0.0.1:8000`.

The interactive OpenAPI documentation is available at `/docs` while the server is running. This guide describes the API contract implemented by the current application.

## Conventions

- Request and response bodies use JSON unless otherwise stated.
- API routes are prefixed with `/api`.
- Successful collection responses use `success`, `data`, and `count`.
- Request validation failures use HTTP `422` and the standard error envelope.
- Business outcomes returned by `POST /api/chat` (including unknown commands and insufficient stock) are represented in the JSON body. Do not infer business success from HTTP status alone; inspect `success`.
- Dates use ISO `YYYY-MM-DD` format where a date query parameter is accepted.
- The configured application timezone defaults to `Asia/Kolkata`.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | API and database health |
| POST | `/api/chat` | Interpret and process a natural-language command |
| GET | `/api/inventory` | List all products and stock levels |
| GET | `/api/inventory/low-stock` | List products at/below their stock threshold |
| GET | `/api/transactions` | List recent transactions |
| GET | `/api/analytics/daily` | Daily sales summary |
| GET | `/api/reminders` | List purchase reminders |
| POST | `/api/reminders` | Create a purchase reminder |

---

## Health

### `GET /api/health`

Checks database connectivity.

**Success — `200 OK`**

```json
{
  "status": "ok",
  "service": "shoppy-api",
  "database": "connected"
}
```

If the database cannot be queried, the endpoint returns `503 Service Unavailable` with a database-unavailable detail.

## Chat

### `POST /api/chat`

Processes a natural-language instruction. The extractor identifies an intent, the API checks required fields and ambiguity, and Python business services execute supported operations.

**Request**

| Field | Type | Constraints | Required |
|---|---|---|---|
| `message` | string | 1–500 characters | Yes |
| `request_id` | string | 1–100 characters; optional idempotency key for sale requests | No |

Example:

```json
{
  "message": "sell 5 kg rice",
  "request_id": "sale-2026-12-17-001"
}
```

Supported intent values include:

- `RECORD_SALE`
- `ADD_STOCK`
- `CHECK_STOCK`
- `LOW_STOCK`
- `DAILY_SUMMARY`
- `PURCHASE_REMINDER`
- `UNKNOWN`

The natural-language extractor accepts English, Hindi, and Hinglish phrasing to the extent supported by the configured extraction path and browser speech recognition.

**Response shape**

```json
{
  "success": true,
  "message": "Sale recorded ...",
  "intent": "RECORD_SALE",
  "data": {
    "product": "Rice",
    "quantity": 5.0,
    "unit": "kg",
    "transaction_id": 12,
    "total_amount": 300.0,
    "remaining_quantity": 25.0,
    "reminder_id": null,
    "reminder_status": null,
    "products": null,
    "total_sales": null,
    "total_transactions": null,
    "date": null
  },
  "requires_clarification": false,
  "clarification": null
}
```

The example values are illustrative. Fields in `data` are nullable and populated according to the operation.

**Intent-specific behavior**

| Intent | Required information | Behavior |
|---|---|---|
| `RECORD_SALE` | Product, quantity, unit | Records a sale using the product's stored selling price; returns transaction ID, total, and remaining stock |
| `ADD_STOCK` | Product, quantity, unit | Adds the requested quantity to inventory |
| `CHECK_STOCK` | Product | Returns current quantity and unit |
| `LOW_STOCK` | None | Returns products at/below their configured threshold |
| `DAILY_SUMMARY` | None | Returns today's sales amount, transaction count, and date |
| `PURCHASE_REMINDER` | Product, quantity | Creates a purchase reminder |
| `UNKNOWN` | Clarification may be required | Returns an unsuccessful response asking the user to clarify |

**Clarification response**

When required fields are missing or the command is ambiguous/unknown, the response has `requires_clarification: true`. For example:

```json
{
  "success": false,
  "message": "Unknown command",
  "intent": "UNKNOWN",
  "data": null,
  "requires_clarification": true,
  "clarification": "Unknown command"
}
```

Exact wording depends on the extraction result.

**Business failure**

A business operation can return `success: false` without requiring clarification. For example, an insufficient-stock sale is rejected and does not decrement inventory. The response includes the failure message and operation data where available.

**Idempotency**

The browser sends a unique `request_id` for each chat submission. If a client retries a sale with the same request ID and identical sale details, the existing transaction is returned rather than recording a second sale. Reusing the same ID for different sale details is rejected. Clients that omit `request_id` do not receive this retry protection.

## Inventory

### `GET /api/inventory`

Returns all products.

### `GET /api/inventory/low-stock`

Returns products whose current quantity is at or below their configured low-stock threshold. Results are ordered by urgency (lowest stock ratio first).

Both endpoints return:

```json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "name": "Rice",
      "hindi_name": "चावल",
      "quantity": 30.0,
      "unit": "kg",
      "low_stock_threshold": 5.0,
      "price": 60.0
    }
  ],
  "count": 1
}
```

The sample product values are illustrative.

## Transactions

### `GET /api/transactions`

Returns recent transactions, newest first.

**Query parameters**

| Parameter | Type | Default | Constraints |
|---|---|---:|---|
| `limit` | integer | 50 | 1–500 |

Example: `GET /api/transactions?limit=20`

Response shape:

```json
{
  "success": true,
  "data": [
    {
      "transaction_id": 12,
      "product_id": 1,
      "product_name": "Rice",
      "transaction_type": "SALE",
      "quantity": 5.0,
      "unit": "kg",
      "unit_price": 60.0,
      "total_amount": 300.0,
      "timestamp": "2026-12-17T10:30:00+05:30"
    }
  ],
  "count": 1
}
```

Each transaction object contains `transaction_id`, `product_id`, `product_name`, `transaction_type` (`SALE` or `RESTOCK`), `quantity`, `unit_price`, `total_amount`, and `timestamp`.

## Daily analytics

### `GET /api/analytics/daily`

Returns daily sales metrics.

**Query parameters**

| Parameter | Type | Default | Description |
|---|---|---|---|
| `date` | date (`YYYY-MM-DD`) | Today in configured timezone | Day to summarize |

Example: `GET /api/analytics/daily?date=2026-12-17`

Response envelope:

```json
{
  "success": true,
  "data": {
    "date": "2026-12-17",
    "total_sales_amount": 300.0,
    "total_transactions": 1,
    "total_quantity_sold": 5.0,
    "product_breakdown": []
  }
}
```

The `data` object is serialized from the daily summary service. Each `product_breakdown` item contains `product_id`, `product_name`, `category`, `quantity_sold`, `unit`, `revenue`, and `transaction_count`.

## Purchase reminders

### `POST /api/reminders`

Creates a reminder for an existing product.

**Request**

| Field | Type | Constraints |
|---|---|---|
| `product_name` | string | 1–100 characters |
| `quantity` | number | Greater than zero |

```json
{
  "product_name": "Rice",
  "quantity": 10
}
```

**Success — `201 Created`**

```json
{
  "success": true,
  "data": [
    {
      "id": 3,
      "product_id": 1,
      "product_name": "Rice",
      "requested_quantity": 10.0,
      "status": "PENDING",
      "created_at": "2026-12-17T10:30:00+05:30"
    }
  ],
  "count": 1
}
```

A reminder for an unknown product returns `400 Bad Request`.

### `GET /api/reminders`

Lists reminders.

**Query parameters**

| Parameter | Type | Default | Description |
|---|---|---|---|
| `pending_only` | boolean | `false` | When true, return pending reminders only |

Example: `GET /api/reminders?pending_only=true`

Response uses the same `success`, `data`, and `count` envelope as reminder creation, with an array of reminder objects.

## Error responses

Validation errors use HTTP `422 Unprocessable Entity` and the standard envelope:

```json
{
  "success": false,
  "message": "Invalid request data",
  "error": {
    "code": "VALIDATION_ERROR",
    "details": {
      "errors": []
    }
  }
}
```

The `errors` array contains Pydantic/FastAPI validation details.

Application exceptions use this envelope:

```json
{
  "success": false,
  "message": "Human-readable error message",
  "error": {
    "code": "ERROR_CODE",
    "details": null
  }
}
```

Known application error codes and their mapped HTTP statuses:

| Code | HTTP status | Meaning |
|---|---:|---|
| `DATABASE_UNAVAILABLE` | 503 | Database cannot be reached |
| `PRODUCT_NOT_FOUND` | 404 | Referenced product does not exist |
| `INSUFFICIENT_STOCK` | 200 | Business rejection; inspect response body |
| `AMBIGUOUS_PRODUCT` | 200 | Product match needs clarification |
| `INVALID_QUANTITY` | 400 | Quantity is invalid |
| `UNIT_MISMATCH` | 400 | Requested unit does not match product unit |
| `UNKNOWN_INTENT` | 200 | Command could not be interpreted |
| `VALIDATION_ERROR` | 422 | Request body or query validation failed |
| `INTERNAL_ERROR` | 500 | Unexpected server error |

Note: Chat route business failures are generally returned as `ChatResponse` objects rather than raised as application exceptions. The table documents the centralized exception handler's mappings; not every code is emitted by every route.

## Interactive reference

Run the application and open:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

The generated OpenAPI schema is the authoritative machine-readable contract for the running application.
