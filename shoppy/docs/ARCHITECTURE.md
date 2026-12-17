# Shoppy Architecture

## 1. System overview

Shoppy is a single-shop retail operations application with a browser-based voice/text interface, a FastAPI backend, Python business services, and a local SQLite database.

Its central design boundary is:

> **The language model interprets the request; Python validates and executes the shop operation.**

The model does not connect to SQLite, issue SQL, mutate inventory, or decide whether a sale succeeded. The backend uses validated intent data to call explicit business services and constructs the response from the service result.

## 2. High-level architecture

```mermaid
flowchart TD
    U[Shopkeeper]
    B[Browser UI<br/>HTML / CSS / JavaScript]
    STT[Web Speech API<br/>speech recognition]
    TTS[Web Speech API<br/>speech synthesis]
    API[FastAPI application]
    EXT[Intent extraction orchestrator]
    NIM[Optional NVIDIA NIM]
    RULE[Deterministic rule extractor]
    VAL[Intent validation<br/>required fields / ambiguity / conflicts]
    DISPATCH[Intent dispatcher]
    SVC[Python business services]
    DB[(SQLite database)]

    U --> B
    B <--> STT
    B <--> TTS
    B -->|JSON over HTTP| API
    API --> EXT
    EXT --> NIM
    EXT --> RULE
    NIM --> VAL
    RULE --> VAL
    VAL --> DISPATCH
    DISPATCH --> SVC
    SVC <--> DB
    SVC -->|operation result| API
    API -->|structured JSON| B
```

The browser's speech features depend on browser support and permissions. Text entry is the alternative input path. The backend can run without NVIDIA credentials using the rule-based extractor.

## 3. Component responsibilities

| Component | Location | Responsibility |
|---|---|---|
| Browser application | `backend/static/` | Assistant and dashboard views, typed commands, microphone interaction, speech output, API calls, and rendering |
| FastAPI application | `backend/api/app.py` | App construction, lifecycle, CORS configuration, routers, static assets, and error handlers |
| API routers and schemas | `backend/api/` | HTTP contract, request validation, response serialization, and dispatch |
| Extraction orchestrator | `backend/agent/extractor.py` | Coordinates LLM and rule extraction, checks conflicts, merges compatible fields, and validates required fields |
| NVIDIA client | `backend/agent/llm.py` | Optional remote intent extraction through NVIDIA NIM |
| Rule engine | `backend/agent/rule_engine.py` | Deterministic pattern-based intent and product extraction |
| Number normalization | `backend/agent/numbers.py` | Recognizes numeric digits and supported English, Hindi, and transliterated Hindi number words |
| Business services | `backend/services/` | Inventory, sales, transactions, daily analytics, and purchase reminders |
| Database layer | `backend/database/` | SQLite connection, schema initialization, migration, and demo seeding |
| Tests | `backend/tests/` | Unit, service, extraction, database, and API behavior verification |

## 4. Natural-language command pipeline

The main interaction endpoint is `POST /api/chat`.

```mermaid
sequenceDiagram
    participant User
    participant Browser
    participant API as FastAPI /chat
    participant Extractor
    participant NIM as NVIDIA NIM (optional)
    participant Rules as Rule extractor
    participant Service as Business service
    participant DB as SQLite

    User->>Browser: Speak or type a command
    Browser->>API: POST message (+ request_id)
    API->>Extractor: extract_intent(message)
    opt NVIDIA configured
        Extractor->>NIM: Request structured intent
        NIM-->>Extractor: Candidate JSON intent or failure
    end
    Extractor->>Rules: Extract deterministic interpretation
    Rules-->>Extractor: Rule intent and product resolution
    Note over Extractor: Check ambiguity and conflicts;<br/>merge only compatible results
    Extractor-->>API: Validated ExtractedIntent
    alt Missing fields, ambiguity, or unknown intent
        API-->>Browser: Clarification response
    else Supported operation
        API->>Service: Call intent-specific Python service
        Service->>DB: Read or mutate data
        DB-->>Service: Persisted result
        Service-->>API: Business operation result
        API-->>Browser: Structured ChatResponse
    end
    Browser-->>User: Render and optionally speak response
```

### 4.1 Structured intent

Both extraction paths target the `ExtractedIntent` Pydantic model. Its fields include:

- `intent`: one of the supported intent types.
- `product_name`, `quantity`, and `unit`: extracted operation details where applicable.
- `confidence`: extraction confidence in the range 0–1.
- `missing_fields` and `clarification`: information needed before execution.
- `extraction_method`: `llm`, `rules`, `llm+rules`, or `none`.
- `spoken_product_name` and `product_resolution`: preserve the original product phrase and expose resolution status/candidates.

Supported intents are `RECORD_SALE`, `ADD_STOCK`, `CHECK_STOCK`, `LOW_STOCK`, `DAILY_SUMMARY`, `PURCHASE_REMINDER`, and `UNKNOWN`.

Required fields are defined per intent in `backend/agent/schemas.py`. For example, a sale requires a product, quantity, and unit; a stock check requires a product; low-stock and daily-summary requests require no product fields.

### 4.2 Optional LLM and deterministic extraction

When an NVIDIA API key is configured, the orchestrator attempts NVIDIA NIM extraction. The client sends the configured model a system prompt and the user's message, parses the returned JSON, and validates it against `ExtractedIntent`.

Provider timeout, HTTP, rate-limit, response-format, JSON-parsing, or schema-validation failures return no LLM result. The deterministic rule extractor remains available and is used as the fallback path.

The rule extractor identifies intents using explicit patterns, normalizes units, extracts product phrases, and uses the product catalogue for resolution. Number normalization supports digits and configured English, Hindi, and transliterated Hindi number vocabulary.

### 4.3 Conflict and ambiguity safety

The orchestrator does not blindly trust a high-confidence LLM result:

- An ambiguous product resolution from the rule path is a hard stop.
- Conflicting non-unknown intents produce a non-executable `UNKNOWN` result.
- Conflicting product names produce a non-executable `UNKNOWN` result.
- Compatible incomplete results may be merged, with required fields checked again.
- Missing required fields lead to clarification rather than dispatch.

The API only calls a business service after the extraction result passes these checks. Unsupported or unclear requests do not become inventory mutations.

## 5. Business operation boundary

The chat router maps each supported intent to a dedicated service:

| Intent | Service operation |
|---|---|
| `RECORD_SALE` | `record_sale()` in `services/transactions.py` |
| `ADD_STOCK` | `add_inventory()` in `services/inventory.py` |
| `CHECK_STOCK` | `check_inventory()` in `services/inventory.py` |
| `LOW_STOCK` | `get_low_stock_products()` in `services/inventory.py` |
| `DAILY_SUMMARY` | `get_daily_summary()` in `services/analytics.py` |
| `PURCHASE_REMINDER` | `create_purchase_reminder()` in `services/reminders.py` |

The service layer owns business rules and database operations. The API layer translates service outcomes into response schemas. In particular, a successful extraction is not itself evidence of a successful sale: the API reports the result returned by the transaction service.

## 6. Data model

The SQLite schema defines three core tables.

```mermaid
erDiagram
    PRODUCTS ||--o{ TRANSACTIONS : has
    PRODUCTS ||--o{ PURCHASE_REMINDERS : has

    PRODUCTS {
        INTEGER product_id PK
        TEXT name
        TEXT hindi_name
        TEXT category
        REAL quantity
        TEXT unit
        REAL low_stock_threshold
        REAL selling_price
        DATETIME created_at
        DATETIME updated_at
    }

    TRANSACTIONS {
        INTEGER transaction_id PK
        INTEGER product_id FK
        TEXT transaction_type
        REAL quantity
        REAL unit_price
        REAL total_amount
        TEXT request_id
        TEXT request_fingerprint
        DATETIME timestamp
    }

    PURCHASE_REMINDERS {
        INTEGER reminder_id PK
        INTEGER product_id FK
        REAL requested_quantity
        TEXT status
        DATETIME created_at
    }
```

### Products

The catalogue stores the canonical product name, optional Hindi name and category, current quantity, unit, low-stock threshold, and selling price. Product names and Hindi names have case-insensitive lookup indexes. Product updates refresh `updated_at` through a SQLite trigger.

### Transactions

A transaction references a product and records either `SALE` or `RESTOCK`, quantity, unit price, total amount, and timestamp. A sale uses the product's stored selling price. Product foreign keys use `ON DELETE RESTRICT`, preserving referenced history.

### Purchase reminders

A reminder references a product and stores the requested purchase quantity, creation time, and status. The allowed statuses are `PENDING`, `COMPLETED`, and `CANCELLED`.

### Relationships

One product can have many transactions and many purchase reminders. Transactions and reminders retain their product relationship through foreign keys; deleting a referenced product is restricted.

## 7. Database lifecycle and migration

The FastAPI lifespan initializes the database before serving requests and closes it during application shutdown.

The database layer:

1. Creates the parent directory for the configured SQLite file if needed.
2. Opens an asynchronous `aiosqlite` connection.
3. Enables WAL mode, foreign keys, and a busy timeout.
4. Executes the schema definition.
5. Checks the existing `transactions` table for `request_id` and `request_fingerprint`.
6. Adds either missing column to an older database.
7. Creates a unique partial index for non-null request IDs.

The migration is additive: it does not rebuild the transaction table or intentionally remove historical transaction rows.

If `SEED_DEMO_ON_EMPTY=true`, demo products are inserted only when the products table is empty. Existing non-empty inventory is not overwritten by demo seeding.

## 8. Sale atomicity and retry idempotency

Sales are the most consequential write operation, so inventory decrement and transaction insertion are performed in one explicit SQLite transaction.

The sale service:

1. Resolves the requested product.
2. Starts a write transaction using `BEGIN IMMEDIATE`.
3. Checks whether the supplied request ID already belongs to a sale.
4. For a repeated ID, compares the stored request fingerprint with the normalized product, quantity, and unit.
5. Rejects reuse of an ID for different sale details; returns the original sale for an identical retry.
6. Re-reads the current product row under the write transaction.
7. Validates unit compatibility and available stock.
8. Decrements stock with a conditional update requiring sufficient quantity.
9. Inserts the sale transaction and request metadata.
10. Commits the transaction.

If an identical request is retried, it does not decrement stock or insert a second sale. A request ID reused for different sale details is rejected. The browser generates a fresh UUID per submission; API clients may supply their own IDs.

The database wrapper serializes access to its shared connection with an asynchronous lock. Transaction failures and cancellation trigger rollback when a transaction remains open. SQLite's write transaction and the conditional stock update provide additional protection against overselling.

Insufficient stock, invalid units, unknown products, or ambiguous products return a failed business result without committing a sale.

## 9. Configuration

Settings are loaded from environment variables and an optional `.env` file by Pydantic Settings.

| Setting | Default | Purpose |
|---|---|---|
| `DATABASE_PATH` | `./data/shoppy.db` | SQLite database path |
| `HOST` | `0.0.0.0` | Uvicorn bind host (README's local command binds to 127.0.0.1) |
| `PORT` | `8000` | Server port |
| `CORS_ORIGINS` | Empty list | Explicit allowed browser origins |
| `NVIDIA_API_KEY` | Unset | Enables optional NVIDIA NIM extraction |
| `NVIDIA_MODEL` | `nvidia/nemotron-3-ultra-550b-a55b` | NVIDIA model identifier |
| `NVIDIA_BASE_URL` | `https://integrate.api.nvidia.com/v1` | NVIDIA API base URL |
| `NVIDIA_TIMEOUT` | `60.0` | Provider request timeout in seconds |
| `TIMEZONE` | `Asia/Kolkata` | Business timezone for date-based summaries and timestamps |
| `SEED_DEMO_ON_EMPTY` | `true` | Seed sample products only for an empty catalogue |

The NVIDIA API key is optional. It must be kept in a local environment file or environment variable and must never be committed.

## 10. Frontend integration

The browser application is served by FastAPI from `backend/static/`. The explicit `/static` mount serves assets, and the root static mount serves the application HTML.

The frontend sends JSON requests to the same-origin `/api` routes. It uses browser speech recognition and speech synthesis when available and keeps typed input as a fallback. The dashboard reads inventory, low-stock, transactions, analytics, and reminder endpoints. After a chat operation, it refreshes dashboard data so the view reflects backend state.

## 11. Testing boundaries

The test suite is organized around the architecture:

- Extraction and number-normalization tests validate language interpretation and required-field behavior.
- Rule-engine tests validate deterministic patterns and product resolution.
- Database tests validate schema setup, persistence, and migration behavior.
- Service tests validate inventory, transactions, analytics, and reminders.
- API tests validate HTTP contracts, orchestration, error handling, and sale idempotency.

Run the full suite and quality checks from the `shoppy/` directory:

```bash
python -m pytest backend/tests -v
python -m ruff check backend
python -m ruff format --check backend
```

## 12. Scope and operational limitations

The current implementation is a local, single-shop application backed by one SQLite database. It does not implement user authentication, multi-shop tenancy, role-based access control, or production deployment hardening. The browser speech layer depends on browser support, microphone permissions, connectivity, and the browser's speech service. NVIDIA interpretation depends on external provider availability and rate limits.

Do not expose this local demonstration directly to the public internet with real shop data. A production deployment would require a separate security, tenancy, backup, monitoring, and operational design.
