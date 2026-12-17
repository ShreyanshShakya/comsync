"""Integration tests for the Phase 3 HTTP API."""

import httpx
import pytest

from backend.agent.llm import LLMExtractor
from backend.agent.schemas import ExtractedIntent, IntentType
from backend.api.app import create_app
from backend.api.routers import chat as chat_router
from backend.services.inventory import find_product_by_name
from backend.services.transactions import record_sale


@pytest.fixture
def api_app():
    """Build an app without owning the test database lifecycle."""
    return create_app()


@pytest.mark.asyncio
async def test_health_endpoint(api_app, seeded_db):
    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["database"] == "connected"


@pytest.mark.asyncio
async def test_chat_endpoint_executes_validated_sale(api_app, seeded_db, monkeypatch):
    async def fake_extract_intent(_message):
        return ExtractedIntent(
            intent=IntentType.RECORD_SALE,
            product_name="Rice",
            quantity=2,
            unit="kg",
            confidence=1.0,
            extraction_method="rules",
        )

    monkeypatch.setattr(chat_router, "extract_intent", fake_extract_intent)
    before = await find_product_by_name("Rice")

    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/chat", json={"message": "sell 2 kg rice"})

    body = response.json()
    after = await find_product_by_name("Rice")
    assert response.status_code == 200
    assert body["success"] is True
    assert body["intent"] == "RECORD_SALE"
    assert body["data"]["remaining_quantity"] == before.quantity - 2
    assert after.quantity == before.quantity - 2


@pytest.mark.asyncio
async def test_chat_ambiguous_or_unknown_intent_does_not_mutate_stock(
    api_app, seeded_db, monkeypatch
):
    async def fake_extract_intent(_message):
        return ExtractedIntent(
            intent=IntentType.UNKNOWN,
            confidence=0.0,
            clarification="Which product did you mean?",
            extraction_method="rules",
        )

    monkeypatch.setattr(chat_router, "extract_intent", fake_extract_intent)
    before = await find_product_by_name("Rice")

    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/chat", json={"message": "sell some rice"})

    after = await find_product_by_name("Rice")
    assert response.status_code == 200
    assert response.json()["requires_clarification"] is True
    assert after.quantity == before.quantity


@pytest.mark.asyncio
async def test_inventory_and_low_stock_endpoints(api_app, seeded_db):
    await seeded_db.execute("UPDATE products SET quantity = 1 WHERE name = 'Tea'")
    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        inventory = await client.get("/api/inventory")
        low_stock = await client.get("/api/inventory/low-stock")

    assert inventory.status_code == 200
    assert inventory.json()["count"] == 10
    assert any(p["name"] == "Tea" for p in low_stock.json()["data"])


@pytest.mark.asyncio
async def test_transactions_endpoint_returns_recorded_sales(api_app, seeded_db):
    await record_sale("Rice", 1, "kg")
    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/transactions?limit=10")

    assert response.status_code == 200
    assert response.json()["count"] >= 1
    assert response.json()["data"][0]["transaction_type"] == "SALE"


@pytest.mark.asyncio
async def test_daily_analytics_endpoint(api_app, seeded_db):
    await record_sale("Rice", 2, "kg")
    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/analytics/daily")

    assert response.status_code == 200
    assert response.json()["data"]["total_transactions"] == 1
    assert response.json()["data"]["total_sales_amount"] == 120.0


@pytest.mark.asyncio
async def test_reminders_endpoints(api_app, seeded_db):
    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        created = await client.post(
            "/api/reminders",
            json={"product_name": "Rice", "quantity": 5},
        )
        listed = await client.get("/api/reminders")

    assert created.status_code == 201
    assert created.json()["count"] == 1
    assert listed.status_code == 200
    assert any(r["product_name"] == "Rice" for r in listed.json()["data"])


@pytest.mark.asyncio
async def test_request_validation_errors_are_structured(api_app, seeded_db):
    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        empty_chat = await client.post("/api/chat", json={"message": ""})
        invalid_limit = await client.get("/api/transactions?limit=0")
        unsupported_due_date = await client.post(
            "/api/reminders",
            json={"product_name": "Rice", "quantity": 2, "due_date": "2026-12-20"},
        )

    assert empty_chat.status_code == 422
    assert empty_chat.json()["success"] is False
    assert empty_chat.json()["error"]["code"] == "VALIDATION_ERROR"
    assert invalid_limit.status_code == 422
    assert unsupported_due_date.status_code == 422


@pytest.mark.asyncio
async def test_chat_insufficient_stock_does_not_mutate_inventory(
    api_app, seeded_db, monkeypatch
):
    async def fake_extract_intent(_message):
        return ExtractedIntent(
            intent=IntentType.RECORD_SALE,
            product_name="Tea",
            quantity=10,
            unit="kg",
            confidence=1.0,
            extraction_method="rules",
        )

    monkeypatch.setattr(chat_router, "extract_intent", fake_extract_intent)
    before = await find_product_by_name("Tea")

    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/chat", json={"message": "sell 10 kg tea"})

    after = await find_product_by_name("Tea")
    assert response.status_code == 200
    assert response.json()["success"] is False
    assert "insufficient stock" in response.json()["message"].lower()
    assert after.quantity == before.quantity


@pytest.mark.asyncio
async def test_voice_interface_is_served_from_root(api_app, seeded_db):
    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        page = await client.get("/")
        script = await client.get("/static/app.js")
        stylesheet = await client.get("/static/styles.css")

    assert page.status_code == 200
    assert "Talk to Shoppy" in page.text
    assert script.status_code == 200
    assert "SpeechRecognition" in script.text
    assert stylesheet.status_code == 200


@pytest.mark.asyncio
async def test_asr_like_unknown_transcript_does_not_mutate_without_llm(
    api_app, seeded_db, monkeypatch
):
    monkeypatch.setattr(LLMExtractor, "is_configured", lambda self: False)
    before = await find_product_by_name("Rice")

    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/chat", json={"message": "cell 10 kg rice"})

    after = await find_product_by_name("Rice")
    assert response.status_code == 200
    assert response.json()["requires_clarification"] is True
    assert after.quantity == before.quantity


@pytest.mark.asyncio
async def test_llm_interpreted_asr_sale_uses_real_transaction_service(
    api_app, seeded_db, monkeypatch
):
    async def interpret_transcript(self, message):
        assert message == "cell 10 kg rice"
        return ExtractedIntent(
            intent=IntentType.RECORD_SALE,
            product_name="Rice",
            quantity=10,
            unit="kg",
            confidence=0.96,
            extraction_method="llm",
            spoken_product_name="rice",
        )

    monkeypatch.setattr(LLMExtractor, "is_configured", lambda self: True)
    monkeypatch.setattr(LLMExtractor, "extract", interpret_transcript)
    before = await find_product_by_name("Rice")

    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/chat", json={"message": "cell 10 kg rice"})

    after = await find_product_by_name("Rice")
    body = response.json()
    assert response.status_code == 200
    assert body["success"] is True
    assert body["intent"] == "RECORD_SALE"
    assert body["data"]["remaining_quantity"] == before.quantity - 10
    assert after.quantity == before.quantity - 10


@pytest.mark.asyncio
async def test_repeated_chat_request_id_records_sale_once(
    api_app, seeded_db, monkeypatch
):
    async def fake_extract_intent(_message):
        return ExtractedIntent(
            intent=IntentType.RECORD_SALE,
            product_name="Tea",
            quantity=1,
            unit="kg",
            confidence=1.0,
            extraction_method="rules",
        )

    monkeypatch.setattr(chat_router, "extract_intent", fake_extract_intent)
    before = await find_product_by_name("Tea")
    request = {"message": "sell 1 kg tea", "request_id": "sale-request-001"}

    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.post("/api/chat", json=request)
        second = await client.post("/api/chat", json=request)

    after = await find_product_by_name("Tea")
    assert first.status_code == second.status_code == 200
    assert first.json()["success"] is True
    assert second.json()["success"] is True
    assert (
        first.json()["data"]["transaction_id"]
        == second.json()["data"]["transaction_id"]
    )
    assert after.quantity == before.quantity - 1


@pytest.mark.asyncio
async def test_chat_request_id_cannot_be_reused_for_different_sale(
    api_app, seeded_db, monkeypatch
):
    extraction_count = 0

    async def fake_extract_intent(_message):
        nonlocal extraction_count
        extraction_count += 1
        return ExtractedIntent(
            intent=IntentType.RECORD_SALE,
            product_name="Tea",
            quantity=2 if extraction_count == 1 else 3,
            unit="kg",
            confidence=1.0,
            extraction_method="rules",
        )

    monkeypatch.setattr(chat_router, "extract_intent", fake_extract_intent)
    before = await find_product_by_name("Tea")
    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.post(
            "/api/chat",
            json={"message": "sell 2 kg tea", "request_id": "sale-request-002"},
        )
        second = await client.post(
            "/api/chat",
            json={"message": "sell 3 kg tea", "request_id": "sale-request-002"},
        )

    after = await find_product_by_name("Tea")
    assert first.json()["success"] is True
    assert second.json()["success"] is False
    assert "different sale" in second.json()["message"].lower()
    assert after.quantity == before.quantity - 2
