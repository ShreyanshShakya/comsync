# Developer Guide

This guide describes how to extend Shoppy without bypassing its validation and transaction-safety boundaries.

## Development principles

1. **Keep language interpretation separate from execution.** The extractor returns a validated `ExtractedIntent`; it must not write to SQLite or report that an operation succeeded.
2. **Keep business rules in services.** API route handlers coordinate requests and services. They should not contain inventory or transaction SQL.
3. **Fail closed on uncertainty.** Missing fields, conflicting interpretations, ambiguous products, and unsupported commands must not trigger a mutation.
4. **Make database mutations atomic.** Operations that update stock and write transaction records must do both in one database transaction.
5. **Test both success and non-mutation paths.** For every new operation, cover valid input, invalid or incomplete input, and failure cases that must leave persisted state unchanged.

## Where changes belong

| Concern | Primary location |
|---|---|
| Intent names and extracted fields | `backend/agent/schemas.py` |
| LLM/rule orchestration and conflict handling | `backend/agent/extractor.py` |
| Deterministic command patterns and unit aliases | `backend/agent/rule_engine.py` |
| Hindi/English number normalization | `backend/agent/numbers.py` |
| NVIDIA NIM request and response handling | `backend/agent/llm.py` |
| HTTP request/response models | `backend/api/schemas.py` |
| Chat command dispatch | `backend/api/routers/chat.py` |
| Inventory operations and product resolution | `backend/services/inventory.py` |
| Sales and transaction operations | `backend/services/transactions.py` |
| Database schema and initialization | `backend/database/schema.sql`, `backend/database/db.py` |
| Automated tests | `backend/tests/` |
| Browser interaction and dashboard | `backend/static/` |

Keep a change in the narrowest layer that owns the behavior. For example, a new product-matching rule belongs in the extraction/product-resolution path, while a stock decrement belongs in a business service.

## Add a new natural-language intent

Use this sequence when introducing an operation that can be requested through chat or voice.

### 1. Define the intent and its required fields

In `backend/agent/schemas.py`:

- Add a member to `IntentType`.
- Add its required fields to `REQUIRED_FIELDS`.
- Add or reuse fields in `ExtractedIntent` only when they are genuinely part of the structured command.

Keep fields typed and explicit. Do not overload an existing intent to represent a materially different business operation.

### 2. Teach the extractors

Update both extraction paths:

- Add deterministic patterns and stop words in `backend/agent/rule_engine.py`.
- Update the instructions and parsing behavior in `backend/agent/llm.py` so the optional model can produce the same schema.
- Preserve the common `ExtractedIntent` contract regardless of which extractor supplies the result.

If the new intent has required fields, ensure `validate_required_fields` produces a useful clarification when they are missing. Review pattern ordering and word overlap so the new patterns do not steal phrases from existing intents.

### 3. Preserve ambiguity and conflict safety

Review `backend/agent/extractor.py` whenever a new intent or field changes interpretation behavior.

- Conflicting LLM and rule intents must not become executable commands.
- Ambiguous product resolution must remain a hard stop.
- Do not silently select one product from an ambiguous phrase.
- Do not add aggressive transcript substitutions that can change the requested action.
- If the meaning cannot be established safely, return `UNKNOWN` or a clarification rather than guessing.

### 4. Implement the business operation

Create or extend a service under `backend/services/`.

- Accept explicit, typed arguments rather than raw natural-language messages.
- Resolve products using the existing product-resolution functions where applicable.
- Validate quantity, unit, product existence, and relevant business constraints in the service.
- Return a structured result describing success or failure.
- Keep SQL and mutation logic out of the extractor and route handler.

For operations that change multiple related records, use `Database.transaction()`. It serializes access and uses an explicit SQLite transaction. Do not split a stock update and its corresponding transaction insert into separate commits.

### 5. Dispatch the intent through the API

Update `backend/api/routers/chat.py`:

- Add a dedicated handler for the new intent.
- Validate required values at the dispatch boundary as a defensive check.
- Call the business service.
- Build the response from the service's actual result.
- Do not return a success response merely because extraction succeeded.

If the operation also needs a direct HTTP endpoint, define its request/response models in `backend/api/schemas.py`, add a focused router, and register it in the application.

### 6. Add tests before considering the feature complete

Add tests at the layer where behavior belongs:

- Schema and extraction tests for intent classification, fields, missing information, and conflicting interpretations.
- Service tests for valid operations, validation failures, and database invariants.
- API tests for request validation, response shape, dispatch, and error behavior.
- Regression tests for existing intents whose phrases or extraction patterns may overlap.

For any failed operation, assert persisted state as well as the returned error. A response assertion alone does not prove that inventory was left unchanged.

## Add or modify a deterministic extraction rule

1. Inspect the existing patterns and their order in `backend/agent/rule_engine.py`.
2. Add the narrowest phrase pattern that expresses the intended command.
3. Add command words to `STOP_WORDS` only if they should not be interpreted as product-name tokens.
4. Reuse the unit aliases and number normalization utilities rather than adding parallel parsers.
5. Add positive tests and near-miss tests. Include examples where the same word appears in a different context.
6. Verify that ambiguous or incomplete input does not produce an executable mutation.

Avoid broad substring matching or global speech autocorrection. A word that is an ASR error in one phrase can be a valid word in another.

## Add a business service

1. Put the operation in the appropriate module under `backend/services/`.
2. Use `get_database()` to access the application database.
3. Validate business constraints in the service, even if the API already validates the request.
4. Use `async with db.transaction() as conn:` for related writes that must commit or roll back together.
5. Return a structured result so callers can distinguish success, expected business failure, and unexpected exceptions.
6. Add service-level tests using the temporary database fixtures in `backend/tests/conftest.py`.

Do not call a route handler from a service, and do not make a service depend on an LLM response.

## Add an API endpoint

1. Define typed request and response models in `backend/api/schemas.py`.
2. Implement the endpoint in the relevant module under `backend/api/routers/`.
3. Delegate business behavior to a service.
4. Return the established response envelope and appropriate HTTP status code.
5. Register a new router in `backend/api/app.py` if it is a separate router.
6. Add API tests for normal responses, validation errors, and service failures.
7. Update `docs/API.md` and the README endpoint overview when the public API changes.

Use the existing chat endpoint as the reference for dispatching extracted intents. Keep HTTP concerns at the API layer and business invariants in services.

## Change the database safely

The database schema is defined in `backend/database/schema.sql`; initialization and compatibility changes are handled in `backend/database/db.py`.

For a schema change:

1. Update the schema definition for newly created databases.
2. Add an idempotent compatibility migration in `Database.init_schema()` for databases that may already exist.
3. Do not assume existing users have an empty database.
4. Preserve existing product and transaction records unless a deliberate data migration is required.
5. Add tests that initialize a fresh database and migrate a database created with the previous schema.
6. Verify that repeated initialization does not fail or apply a migration destructively.

The transaction request-id migration is an example of adding nullable columns and a partial unique index while retaining historical transaction rows.

## Test and quality workflow

Run commands from the `shoppy/` project directory with the virtual environment activated.

Install development dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Run the full test suite:

```bash
python -m pytest backend/tests -v
```

Run Ruff checks:

```bash
python -m ruff check backend
python -m ruff format --check backend
```

If formatting reports changes, apply the formatter and rerun both checks:

```bash
python -m ruff format backend
python -m ruff check backend
python -m ruff format --check backend
```

Before submitting a change:

- Run the complete test suite, not only the tests added for the feature.
- Check that tests use isolated temporary databases and do not modify the demo database.
- Inspect `git diff` for accidental changes, secrets, local databases, and generated files.
- Update relevant documentation and examples.
- Report the actual test and lint results; do not describe unrun checks as passing.

## Manual end-to-end verification

For changes that affect the chat pipeline or browser integration, also run Shoppy locally and verify a representative command from the user interface or API.

Use a separate database for manual testing so demo or personal data is not modified. For example, in PowerShell:

```powershell
$env:DATABASE_PATH = ".\\data\\shoppy_dev_check.db"
python -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
```

Verify both the intended success path and at least one safe failure path. For a sale, confirm the inventory change and transaction record after success, then confirm that an insufficient-stock request leaves inventory and transaction history unchanged.

## Pull request checklist

- [ ] The change is implemented in the correct layer.
- [ ] Extracted data is validated before dispatch.
- [ ] Ambiguous or conflicting commands cannot mutate data.
- [ ] Related database writes are atomic.
- [ ] Request retries cannot duplicate a sale where idempotency applies.
- [ ] Tests cover success, failure, and non-mutation behavior.
- [ ] Full pytest suite passes.
- [ ] Ruff check and format check pass.
- [ ] API and architecture documentation are updated when needed.
- [ ] No `.env`, API keys, local database files, or unrelated changes are included.
