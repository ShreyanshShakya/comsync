# Shoppy — Voice-First Retail Assistant

**A voice-first retail assistant for small Indian grocery and neighbourhood shops.**

Shoppy helps shopkeepers record sales, update stock, check inventory, identify low-stock products, review daily sales, and create purchase reminders using natural-language voice or text commands in English, Hindi, and Hinglish.

> **Core design:** The language model interprets the request; Python validates and executes shop operations. The LLM never writes directly to the database or decides whether a transaction succeeded.

## Features

- **Voice and text interaction:** Speak through the browser microphone or type commands.
- **Multilingual interaction:** English, Hindi, and Hinglish command support, with browser speech recognition language selection.
- **Sales recording:** Record product sales and calculate totals from the stored selling price.
- **Stock management:** Add stock and check current inventory.
- **Low-stock monitoring:** Identify products at or below their configured stock threshold.
- **Daily sales summary:** View today's sales amount, transaction count, and quantity sold.
- **Purchase reminders:** Create and review pending reminders for products to reorder.
- **Shop dashboard:** Review inventory, low-stock products, recent transactions, daily metrics, and reminders.
- **Safe execution:** Validate extracted commands before calling Python business services; reject insufficient-stock sales without changing inventory.
- **Optional NVIDIA Nemotron interpretation:** Use NVIDIA NIM for more flexible natural-language and speech-transcript interpretation. A deterministic rule-based extractor remains available when the API key is not configured or the provider request fails.

## Architecture

```text
Browser (HTML, CSS, JavaScript)
  ├── Web Speech API (speech recognition and speech synthesis)
  └── Typed command fallback
             |
             v
        FastAPI application
             |
             v
      Intent extraction layer
       ├── NVIDIA NIM (optional)
       └── Deterministic rule-based fallback
             |
             v
    Validation and intent dispatch
             |
             v
       Python business services
       ├── Inventory
       ├── Sales and transactions
       ├── Daily analytics
       └── Purchase reminders
             |
             v
          SQLite database
```

The browser uses the Web Speech API where supported. Voice recognition availability and language quality depend on the browser and its speech service; typed input remains available as a fallback.

## Technology stack

- **Backend:** Python, FastAPI, Pydantic
- **Database:** SQLite with aiosqlite
- **AI interpretation:** NVIDIA NIM API (optional), plus deterministic rule-based extraction
- **Frontend:** HTML, CSS, vanilla JavaScript
- **Browser voice:** Web Speech API
- **Testing and quality:** pytest, pytest-asyncio, Ruff

## Requirements

- Python 3.10 or newer (Python 3.11+ recommended)
- pip
- A modern browser; Chrome or Edge is recommended for voice input
- NVIDIA API key only if you want NVIDIA-powered interpretation

## Setup

The application code lives in the `shoppy/` directory. Start from the repository root and enter the application directory:

```bash
cd shoppy
```

### 1. Create and activate a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

Install the runtime dependencies from the manifest:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

For development and tests, install the development manifest instead. It includes the runtime dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

### 3. Configure environment variables

Copy the example file:

**Windows PowerShell**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cp .env.example .env
```

The application works without an NVIDIA API key using the rule-based extractor. To enable NVIDIA-powered interpretation, add your own key to `.env`:

```dotenv
NVIDIA_API_KEY=your_nvidia_api_key_here
NVIDIA_MODEL=nvidia/nemotron-3-ultra-550b-a55b
NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1
NVIDIA_TIMEOUT=60.0

DATABASE_PATH=./data/shoppy.db
HOST=0.0.0.0
PORT=8000
TIMEZONE=Asia/Kolkata
SEED_DEMO_ON_EMPTY=true
```

Get an NVIDIA API key from the [NVIDIA Developer Platform](https://build.nvidia.com/). API availability, rate limits, and any applicable usage charges are controlled by NVIDIA.

**Security:** Never commit your `.env` file or share a personal API key. The repository-root `.gitignore` excludes environment-specific files and allows `.env.example`.

## Run Shoppy

From the `shoppy/` directory, start the application:

```bash
python -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** in your browser.

Useful URLs:

- Application: http://127.0.0.1:8000
- API health: http://127.0.0.1:8000/api/health
- Interactive API documentation: http://127.0.0.1:8000/docs

On startup, Shoppy initializes the SQLite schema and applies the backward-compatible transaction idempotency migration. If demo seeding is enabled and the products table is empty, it inserts the sample catalogue. Existing non-empty inventory is not overwritten by demo seeding.

## Try the demo

The initial demo catalogue includes Aata, Rice, Sugar, Milk, Maggi, Biscuit, Oil, Salt, Tea, and Soap.

Try these commands in the assistant view (type them or use the microphone):

| Task | Example command |
|---|---|
| Record a sale | `sell 5 kg rice` |
| Add stock | `add 10 kg aata` |
| Check inventory | `how much rice is left` |
| Find low-stock products | `low stock products` |
| Daily sales summary | `today sales` |
| Create a purchase reminder | `remind me to order 10 kg aata` |

You can also open the **Dashboard** view to inspect today's metrics, inventory, low-stock products, recent transactions, and purchase reminders.

For voice input, allow microphone access when prompted. Select the appropriate recognition language in the interface. If the browser does not support speech recognition or microphone access is unavailable, use the text input.

## API overview

For endpoint details, request/response schemas, examples, query parameters, idempotency behavior, and error codes, see the [API reference](shoppy/docs/API.md). For component responsibilities, request flow, data model, transaction safety, and configuration, see the [architecture guide](shoppy/docs/ARCHITECTURE.md). Developers extending Shoppy should start with the [developer guide](shoppy/docs/DEVELOPMENT.md), which documents how to add intents, services, endpoints, database changes, and tests safely.

The FastAPI application exposes these endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Check application and database health |
| POST | `/api/chat` | Interpret and process a natural-language shop command |
| GET | `/api/inventory` | List inventory |
| GET | `/api/inventory/low-stock` | List products at or below their low-stock threshold |
| GET | `/api/transactions` | List recent transactions |
| GET | `/api/analytics/daily` | Retrieve today's sales metrics |
| POST | `/api/reminders` | Create a purchase reminder |
| GET | `/api/reminders` | List purchase reminders |

See [the interactive API documentation](http://127.0.0.1:8000/docs) while the application is running for request and response schemas.

## Data and safety

- The default database is `./data/shoppy.db`; override it with `DATABASE_PATH`.
- The application timezone defaults to `Asia/Kolkata`; override it with `TIMEZONE`.
- Sales are recorded through Python business services and database transactions.
- A sale is rejected when available stock is insufficient; the failed operation does not decrement inventory.
- Chat requests can include a `request_id`. The browser generates one per submission so a retry with the same ID does not execute the same sale twice. Reusing an ID for different sale details is rejected.
- Existing SQLite databases are migrated to add the idempotency fields and unique index without deleting existing transaction records.
- The LLM is used for interpretation only. The application validates extracted fields and relies on the business-service result before reporting an operation as successful.
- If NVIDIA inference is unavailable, the extractor falls back to deterministic rules. Ambiguous or unsupported commands may require clarification rather than being guessed.

## Run tests and checks

Run from the `shoppy/` directory:

```bash
python -m pytest backend/tests -v
python -m ruff check backend
python -m ruff format --check backend
```

## Current limitations

- Browser speech recognition depends on browser support, microphone permissions, network connectivity, and the browser's configured speech service. Text input is the fallback.
- NVIDIA-powered interpretation requires a valid NVIDIA API key and is subject to provider availability and rate limits.
- The current application is a local demonstration for a single shop database. It does not provide user authentication, multi-shop tenancy, or production deployment hardening. Do not expose it directly to the public internet with real business data.

## Repository structure

```text
comsync/
├── README.md
├── .gitignore
└── shoppy/
    ├── .env.example
    ├── requirements.txt
    ├── requirements-dev.txt
    ├── docs/
    │   ├── API.md
    │   ├── ARCHITECTURE.md
    │   └── DEVELOPMENT.md
    └── backend/
        ├── agent/       # Intent schemas, rule extraction, optional NVIDIA client
        ├── api/         # FastAPI app, schemas, and route handlers
        ├── database/    # SQLite schema, migrations, and demo seed data
        ├── services/    # Inventory, transactions, analytics, reminders
        ├── static/      # Browser UI, styles, and voice interaction
        └── tests/       # Backend and API tests
```
