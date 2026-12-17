"""Intent extractor integration tests."""

from unittest.mock import MagicMock, patch

import pytest

from backend.agent.extractor import extract_intent, extract_intent_sync
from backend.agent.llm import LLMExtractor
from backend.agent.prompts import SYSTEM_PROMPT
from backend.agent.schemas import ExtractedIntent, IntentType


class TestExtractorSync:
    """Test synchronous extraction (rule engine only)."""

    def test_basic_sale(self):
        result = extract_intent_sync("sell 5 kg rice")
        assert result.intent == IntentType.RECORD_SALE
        assert result.product_name == "Rice"
        assert result.quantity == 5.0
        assert result.unit == "kg"
        assert result.extraction_method == "rules"

    def test_hindi_sale(self):
        result = extract_intent_sync("paanch kilo chawal bike")
        assert result.intent == IntentType.RECORD_SALE
        assert result.product_name == "Rice"
        assert result.quantity == 5.0
        assert result.unit == "kg"

    def test_add_stock(self):
        result = extract_intent_sync("add 10 kg aata")
        assert result.intent == IntentType.ADD_STOCK
        assert result.product_name == "Aata"
        assert result.quantity == 10.0
        assert result.unit == "kg"

    def test_check_stock(self):
        result = extract_intent_sync("kitna doodh bacha hai")
        assert result.intent == IntentType.CHECK_STOCK
        assert result.product_name == "Milk"

    def test_low_stock(self):
        result = extract_intent_sync("low stock products batao")
        assert result.intent == IntentType.LOW_STOCK

    def test_daily_summary(self):
        result = extract_intent_sync("aaj ki sale batao")
        assert result.intent == IntentType.DAILY_SUMMARY

    def test_purchase_reminder(self):
        result = extract_intent_sync("kal 10 kilo aata mangwana hai")
        assert result.intent == IntentType.PURCHASE_REMINDER
        assert result.product_name == "Aata"
        assert result.quantity == 10.0

    def test_unknown(self):
        result = extract_intent_sync("tell me a joke")
        assert result.intent == IntentType.UNKNOWN

    def test_empty(self):
        result = extract_intent_sync("")
        assert result.intent == IntentType.UNKNOWN
        assert result.clarification == "Empty message"


class TestLLMExtractor:
    """Test LLM extractor with mocked responses."""

    @pytest.mark.asyncio
    async def test_llm_success(self):
        """Test successful LLM extraction."""
        with patch("backend.agent.llm.LLMExtractor.extract") as mock_extract:
            mock_extract.return_value = ExtractedIntent(
                intent=IntentType.RECORD_SALE,
                product_name="Rice",
                quantity=5.0,
                unit="kg",
                confidence=0.95,
                missing_fields=[],
                clarification=None,
                extraction_method="llm",
            )

            llm = LLMExtractor()
            # Force configured
            llm.api_key = "test-key"
            llm.model = "test-model"

            result = await llm.extract("sell 5 kg rice")
            assert result.intent == IntentType.RECORD_SALE
            assert result.extraction_method == "llm"

    @pytest.mark.asyncio
    async def test_missing_api_key(self):
        """Test fallback when API key missing."""
        llm = LLMExtractor()
        llm.api_key = None
        llm.model = "test-model"

        result = await llm.extract("sell 5 kg rice")
        assert result is None

    @pytest.mark.asyncio
    async def test_missing_model(self):
        """Test fallback when model missing."""
        llm = LLMExtractor()
        llm.api_key = "test-key"
        llm.model = None

        result = await llm.extract("sell 5 kg rice")
        assert result is None

    @pytest.mark.asyncio
    async def test_nvidia_request_contract(self):
        """Send extraction requests to the native NVIDIA NIM endpoint."""
        with patch("backend.agent.llm.httpx.AsyncClient") as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"intent":"RECORD_SALE","product_name":"Rice",'
                                '"quantity":5,"unit":"kg","confidence":0.95,'
                                '"missing_fields":[]}'
                            )
                        }
                    }
                ]
            }
            mock_client.return_value.__aenter__.return_value.post.return_value = (
                mock_response
            )

            llm = LLMExtractor()
            llm.api_key = "nvidia-test-key"
            llm.model = "nvidia/nemotron-3-ultra-550b-a55b"
            llm.base_url = "https://integrate.api.nvidia.com/v1"

            result = await llm.extract("sell 5 kg rice")

            call = mock_client.return_value.__aenter__.return_value.post.call_args
            assert call.args[0] == (
                "https://integrate.api.nvidia.com/v1/chat/completions"
            )
            assert call.kwargs["headers"]["Authorization"] == (
                "Bearer nvidia-test-key"
            )
            assert call.kwargs["json"]["model"] == (
                "nvidia/nemotron-3-ultra-550b-a55b"
            )
            assert call.kwargs["json"]["stream"] is False
            assert call.kwargs["json"]["reasoning_effort"] == "none"
            assert result is not None
            assert result.intent == IntentType.RECORD_SALE
            assert result.extraction_method == "llm"

    def test_parse_json_content_accepts_fenced_json(self):
        parsed = LLMExtractor._parse_json_content(
            '```json\n{"intent":"UNKNOWN"}\n```'
        )
        assert parsed == {"intent": "UNKNOWN"}

    @pytest.mark.asyncio
    async def test_timeout_fallback(self):
        """Test fallback on timeout."""
        with patch("backend.agent.llm.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post.side_effect = (
                __import__("httpx").TimeoutException("Timeout")
            )

            llm = LLMExtractor()
            llm.api_key = "test-key"
            llm.model = "test-model"

            result = await llm.extract("sell 5 kg rice")
            assert result is None

    @pytest.mark.asyncio
    async def test_429_fallback(self):
        """Test fallback on rate limit."""
        with patch("backend.agent.llm.httpx.AsyncClient") as mock_client:
            mock_resp = MagicMock()
            mock_resp.status_code = 429
            mock_client.return_value.__aenter__.return_value.post.return_value = (
                mock_resp
            )

            llm = LLMExtractor()
            llm.api_key = "test-key"
            llm.model = "test-model"

            result = await llm.extract("sell 5 kg rice")
            assert result is None

    @pytest.mark.asyncio
    async def test_network_error_fallback(self):
        """Test fallback on network error."""
        with patch("backend.agent.llm.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post.side_effect = (
                __import__("httpx").RequestError("Network error")
            )

            llm = LLMExtractor()
            llm.api_key = "test-key"
            llm.model = "test-model"

            result = await llm.extract("sell 5 kg rice")
            assert result is None

    @pytest.mark.asyncio
    async def test_invalid_json_fallback(self):
        """Test fallback on invalid JSON."""
        with patch("backend.agent.llm.httpx.AsyncClient") as mock_client:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {
                "choices": [{"message": {"content": "not valid json"}}]
            }
            mock_client.return_value.__aenter__.return_value.post.return_value = (
                mock_resp
            )

            llm = LLMExtractor()
            llm.api_key = "test-key"
            llm.model = "test-model"

            result = await llm.extract("sell 5 kg rice")
            assert result is None

    @pytest.mark.asyncio
    async def test_invalid_schema_fallback(self):
        """Test fallback on invalid Pydantic schema."""
        with patch("backend.agent.llm.httpx.AsyncClient") as mock_client:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {
                "choices": [
                    {"message": {"content": '{"intent": "INVALID", "confidence": 0.9}'}}
                ]
            }
            mock_client.return_value.__aenter__.return_value.post.return_value = (
                mock_resp
            )

            llm = LLMExtractor()
            llm.api_key = "test-key"
            llm.model = "test-model"

            result = await llm.extract("sell 5 kg rice")
            assert result is None

    @pytest.mark.asyncio
    async def test_http_error_fallback(self):
        """Test fallback on HTTP error."""
        with patch("backend.agent.llm.httpx.AsyncClient") as mock_client:
            mock_resp = MagicMock()
            mock_resp.status_code = 500
            mock_resp.raise_for_status.side_effect = __import__(
                "httpx"
            ).HTTPStatusError("Server error", request=MagicMock(), response=mock_resp)
            mock_client.return_value.__aenter__.return_value.post.return_value = (
                mock_resp
            )

            llm = LLMExtractor()
            llm.api_key = "test-key"
            llm.model = "test-model"

            result = await llm.extract("sell 5 kg rice")
            assert result is None


class TestASRInterpretation:
    """Test cautious interpretation of speech-recognition transcripts."""

    def test_prompt_documents_contextual_asr_correction(self):
        assert '"cell 10 kg rice"' in SYSTEM_PROMPT
        assert "Do not treat every occurrence of" in SYSTEM_PROMPT
        assert "Ask for clarification" in SYSTEM_PROMPT

    def test_rules_do_not_guess_cell_means_sell(self):
        result = extract_intent_sync("cell 10 kg rice")
        assert result.intent == IntentType.UNKNOWN

    @pytest.mark.asyncio
    async def test_llm_can_interpret_cell_as_sell_with_context(self, async_seeded_db):
        with (
            patch("backend.agent.llm.LLMExtractor.is_configured", return_value=True),
            patch("backend.agent.llm.LLMExtractor.extract") as mock_llm,
        ):
            mock_llm.return_value = ExtractedIntent(
                intent=IntentType.RECORD_SALE,
                product_name="Rice",
                quantity=10.0,
                unit="kg",
                confidence=0.96,
                missing_fields=[],
                extraction_method="llm",
                spoken_product_name="rice",
            )
            result = await extract_intent("cell 10 kg rice")

        assert result.intent == IntentType.RECORD_SALE
        assert result.product_name == "Rice"
        assert result.quantity == 10.0
        assert result.unit == "kg"
        assert result.extraction_method == "llm+rules"


class TestExtractorIntegration:
    """Test full extractor with fallback."""

    @pytest.mark.asyncio
    async def test_llm_to_rules_fallback(self, async_seeded_db):
        """Test LLM failure falls back to rules."""
        with patch("backend.agent.llm.LLMExtractor.is_configured") as mock_config:
            mock_config.return_value = True
            with patch("backend.agent.llm.LLMExtractor.extract") as mock_llm:
                mock_llm.return_value = None  # LLM fails

                result = await extract_intent("sell 5 kg rice")
                assert result.intent == IntentType.RECORD_SALE
                assert result.product_name == "Rice"
                assert result.extraction_method == "rules"

    @pytest.mark.asyncio
    async def test_llm_invalid_intent_fallback(self, async_seeded_db):
        """Test LLM returning invalid intent falls back to rules."""
        with patch("backend.agent.llm.LLMExtractor.is_configured") as mock_config:
            mock_config.return_value = True
            with patch("backend.agent.llm.LLMExtractor.extract") as mock_llm:
                mock_llm.return_value = ExtractedIntent(
                    intent=IntentType.UNKNOWN,  # LLM couldn't classify
                    confidence=0.1,
                    extraction_method="llm",
                )

                result = await extract_intent("sell 5 kg rice")
                assert result.intent == IntentType.RECORD_SALE
                assert result.extraction_method == "rules"

    @pytest.mark.asyncio
    async def test_llm_missing_fields_fallback(self, async_seeded_db):
        """Test LLM missing required fields triggers clarification."""
        with patch("backend.agent.llm.LLMExtractor.is_configured") as mock_config:
            mock_config.return_value = True
            with patch("backend.agent.llm.LLMExtractor.extract") as mock_llm:
                # LLM returns sale without quantity/unit
                mock_llm.return_value = ExtractedIntent(
                    intent=IntentType.RECORD_SALE,
                    product_name="Rice",
                    quantity=None,
                    unit=None,
                    confidence=0.8,
                    missing_fields=[],
                    clarification=None,
                    extraction_method="llm",
                )

                result = await extract_intent("chawal bech do")
                assert result.intent == IntentType.RECORD_SALE
                assert "quantity" in result.missing_fields
                assert "unit" in result.missing_fields
                assert result.clarification is not None

    @pytest.mark.asyncio
    async def test_no_api_key_uses_rules(self, async_seeded_db):
        """Test no API key uses rules directly."""
        with patch("backend.agent.llm.LLMExtractor.is_configured") as mock_config:
            mock_config.return_value = False

            result = await extract_intent("sell 5 kg rice")
            assert result.intent == IntentType.RECORD_SALE
            assert result.extraction_method == "rules"

    @pytest.mark.asyncio
    async def test_unknown_intent_from_llm(self, async_seeded_db):
        """Test LLM returning UNKNOWN falls back to rules."""
        with patch("backend.agent.llm.LLMExtractor.is_configured") as mock_config:
            mock_config.return_value = True
            with patch("backend.agent.llm.LLMExtractor.extract") as mock_llm:
                mock_llm.return_value = ExtractedIntent(
                    intent=IntentType.UNKNOWN,
                    confidence=0.2,
                    extraction_method="llm",
                )

                result = await extract_intent("tell me a joke")
                assert result.intent == IntentType.UNKNOWN
                # Should still fallback to rules for UNKNOWN


class TestDatabaseIsolation:
    """Verify extraction doesn't modify database."""

    @pytest.mark.asyncio
    async def test_no_db_changes_during_extraction(self, async_seeded_db):
        """Ensure extraction is read-only."""
        from backend.services.inventory import get_all_products
        from backend.services.transactions import get_recent_transactions

        # Capture state before
        products_before = await get_all_products()
        txns_before = await get_recent_transactions()

        # Run extraction
        await extract_intent("sell 5 kg rice")
        await extract_intent("add 10 kg aata")
        await extract_intent("kitna chawal bacha hai")
        await extract_intent("tell me a joke")

        # Capture state after
        products_after = await get_all_products()
        txns_after = await get_recent_transactions()

        # Verify no changes
        assert len(products_after) == len(products_before)
        assert len(txns_after) == len(txns_before)

        for p1, p2 in zip(products_before, products_after):
            assert p1.quantity == p2.quantity
            assert p1.name == p2.name


class TestEndToEnd:
    """End-to-end extraction tests matching spec examples."""

    @pytest.mark.asyncio
    async def test_spec_examples(self, async_seeded_db):
        """Test all examples from specification."""
        test_cases = [
            # (input, expected_intent, expected_product, expected_qty, expected_unit)
            ("Sell 5 kg rice", IntentType.RECORD_SALE, "Rice", 5.0, "kg"),
            ("Paanch kilo chawal bike", IntentType.RECORD_SALE, "Rice", 5.0, "kg"),
            ("10 packet Maggi add karo", IntentType.ADD_STOCK, "Maggi", 10.0, "packet"),
            ("Kitna doodh bacha hai?", IntentType.CHECK_STOCK, "Milk", None, None),
            ("How much rice is left", IntentType.CHECK_STOCK, "Rice", None, None),
            ("Low stock products batao", IntentType.LOW_STOCK, None, None, None),
            ("Aaj ki sale batao", IntentType.DAILY_SUMMARY, None, None, None),
            ("Aaj kitni kamai hui?", IntentType.DAILY_SUMMARY, None, None, None),
            ("Cheeni kam hai kya?", IntentType.CHECK_STOCK, "Sugar", None, None),
            (
                "Kal 10 kilo aata mangwana hai",
                IntentType.PURCHASE_REMINDER,
                "Aata",
                10.0,
                "kg",
            ),
        ]

        for text, intent, product, qty, unit in test_cases:
            result = await extract_intent(text)
            assert result.intent == intent, f"Failed for: {text}"
            if product:
                assert result.product_name == product, f"Product mismatch for: {text}"
            if qty is not None:
                assert result.quantity == qty, f"Qty mismatch for: {text}"
            if unit:
                assert result.unit == unit, f"Unit mismatch for: {text}"

    @pytest.mark.asyncio
    async def test_clarification_examples(self, async_seeded_db):
        """Test clarification cases from spec."""
        # Missing quantity
        result = await extract_intent("Chawal bech do")
        assert result.intent == IntentType.RECORD_SALE
        assert "quantity" in result.missing_fields
        assert result.clarification is not None

        # Missing product
        result = await extract_intent("10 kilo bech do")
        assert result.intent == IntentType.RECORD_SALE
        assert "product_name" in result.missing_fields

        # Ambiguous product - no explicit verb
        result = await extract_intent("Paanch kilo chawal ya aata?")
        assert result.intent == IntentType.UNKNOWN
        assert result.clarification is not None

        # Unknown
        result = await extract_intent("Tell me a joke")
        assert result.intent == IntentType.UNKNOWN


class TestProductResolution:
    """Test the new ambiguity-aware product resolution."""

    @pytest.mark.asyncio
    async def test_resolve_known_product(self, async_seeded_db):
        """Test resolving a known product."""
        from backend.services.inventory import resolve_product_candidates

        result = await resolve_product_candidates("rice")
        assert result.status == "FOUND"
        assert result.product is not None
        assert result.product.name == "Rice"
        assert result.spoken_phrase == "rice"

    @pytest.mark.asyncio
    async def test_resolve_hindi_product(self, async_seeded_db):
        """Test resolving a product by Hindi name."""
        from backend.services.inventory import resolve_product_candidates

        result = await resolve_product_candidates("chawal")
        assert result.status == "FOUND"
        assert result.product is not None
        assert result.product.name == "Rice"

    @pytest.mark.asyncio
    async def test_resolve_transliterated(self, async_seeded_db):
        """Test resolving by transliterated name."""
        from backend.services.inventory import resolve_product_candidates

        result = await resolve_product_candidates("chaawal")
        assert result.status == "FOUND"
        assert result.product.name == "Rice"

    @pytest.mark.asyncio
    async def test_unknown_product(self, async_seeded_db):
        """Test unknown product returns NOT_FOUND."""
        from backend.services.inventory import resolve_product_candidates

        result = await resolve_product_candidates("unknownproduct")
        assert result.status == "NOT_FOUND"
        assert result.product is None

    @pytest.mark.asyncio
    async def test_ambiguous_explicit(self, async_seeded_db):
        """Test explicit ambiguity detection (rice or aata)."""
        from backend.services.inventory import resolve_product_candidates

        result = await resolve_product_candidates("rice or aata")
        assert result.status == "AMBIGUOUS"
        assert len(result.candidates) >= 2
        candidate_names = [c.name for c in result.candidates]
        assert "Rice" in candidate_names
        assert "Aata" in candidate_names

    @pytest.mark.asyncio
    async def test_ambiguous_ya(self, async_seeded_db):
        """Test Hindi 'ya' for ambiguity detection."""
        from backend.services.inventory import resolve_product_candidates

        result = await resolve_product_candidates("chawal ya aata")
        assert result.status == "AMBIGUOUS"
        assert len(result.candidates) >= 2

    @pytest.mark.asyncio
    async def test_partial_match_fallback(self, async_seeded_db):
        """Test partial matching for single product."""
        from backend.services.inventory import resolve_product_candidates

        # "cheeni" should match "Sugar" via transliteration
        result = await resolve_product_candidates("cheeni")
        assert result.status == "FOUND"
        assert result.product.name == "Sugar"

    @pytest.mark.asyncio
    async def test_completely_unknown_product(self, async_seeded_db):
        """Test completely unknown product."""
        from backend.services.inventory import resolve_product_candidates

        result = await resolve_product_candidates("completelyunknownproduct")
        assert result.status == "NOT_FOUND"
        assert result.product is None


class TestLLMToRuleMerging:
    """Test LLM and rule engine merging behavior."""

    @pytest.mark.asyncio
    async def test_complete_llm_preferred(self, async_seeded_db):
        """Complete LLM result should be preferred."""
        with patch("backend.agent.llm.LLMExtractor.is_configured") as mock_config:
            mock_config.return_value = True
            with patch("backend.agent.llm.LLMExtractor.extract") as mock_llm:
                mock_llm.return_value = ExtractedIntent(
                    intent=IntentType.RECORD_SALE,
                    product_name="Rice",
                    quantity=5.0,
                    unit="kg",
                    confidence=0.95,
                    missing_fields=[],
                    clarification=None,
                    extraction_method="llm",
                )

                result = await extract_intent("sell 5 kg rice")
                assert result.intent == IntentType.RECORD_SALE
                assert result.extraction_method == "llm"

    @pytest.mark.asyncio
    async def test_llm_missing_fields_merged_with_rules(self, async_seeded_db):
        """LLM missing fields should be filled from rules."""
        with patch("backend.agent.llm.LLMExtractor.is_configured") as mock_config:
            mock_config.return_value = True
            with patch("backend.agent.llm.LLMExtractor.extract") as mock_llm:
                # LLM returns sale without unit
                mock_llm.return_value = ExtractedIntent(
                    intent=IntentType.RECORD_SALE,
                    product_name="Rice",
                    quantity=5.0,
                    unit=None,
                    confidence=0.8,
                    missing_fields=["unit"],
                    clarification=None,
                    extraction_method="llm",
                )

                result = await extract_intent("sell 5 kg rice")
                assert result.intent == IntentType.RECORD_SALE
                assert result.unit == "kg"
                assert result.extraction_method == "llm+rules"

    @pytest.mark.asyncio
    async def test_conflicting_intents_not_merged(self, async_seeded_db):
        """Conflicting intents should not be merged."""
        with patch("backend.agent.llm.LLMExtractor.is_configured") as mock_config:
            mock_config.return_value = True
            with patch("backend.agent.llm.LLMExtractor.extract") as mock_llm:
                mock_llm.return_value = ExtractedIntent(
                    intent=IntentType.RECORD_SALE,
                    product_name="Rice",
                    quantity=5.0,
                    unit="kg",
                    confidence=0.8,
                    missing_fields=[],
                    clarification=None,
                    extraction_method="llm",
                )

                with patch(
                    "backend.agent.rule_engine.RuleExtractor.extract_async"
                ) as mock_rules:
                    mock_rules.return_value = ExtractedIntent(
                        intent=IntentType.ADD_STOCK,
                        product_name="Rice",
                        quantity=5.0,
                        unit="kg",
                        confidence=0.9,
                        missing_fields=[],
                        clarification=None,
                        extraction_method="rules",
                    )

                    result = await extract_intent("sell 5 kg rice")
                    # Should not merge conflicting intents
                    assert result.intent == IntentType.UNKNOWN
                    assert result.product_name is None
                    assert result.quantity is None
                    assert result.unit is None
                    assert result.clarification is not None
                    assert (
                        "Conflicting" in result.clarification
                        or "conflicting" in result.clarification.lower()
                    )

    @pytest.mark.asyncio
    async def test_conflicting_products_not_merged(self, async_seeded_db):
        """Conflicting products should not be silently merged."""
        with patch("backend.agent.llm.LLMExtractor.is_configured") as mock_config:
            mock_config.return_value = True
            with patch("backend.agent.llm.LLMExtractor.extract") as mock_llm:
                mock_llm.return_value = ExtractedIntent(
                    intent=IntentType.RECORD_SALE,
                    product_name="Rice",
                    quantity=5.0,
                    unit="kg",
                    confidence=0.8,
                    missing_fields=[],
                    clarification=None,
                    extraction_method="llm",
                )

                with patch(
                    "backend.agent.rule_engine.RuleExtractor.extract_async"
                ) as mock_rules:
                    mock_rules.return_value = ExtractedIntent(
                        intent=IntentType.RECORD_SALE,
                        product_name="Aata",
                        quantity=5.0,
                        unit="kg",
                        confidence=0.9,
                        missing_fields=[],
                        clarification=None,
                        extraction_method="rules",
                    )

                    result = await extract_intent("sell 5 kg rice")
                    # A product disagreement must not expose executable fields.
                    assert result.intent == IntentType.UNKNOWN
                    assert result.product_name is None
                    assert result.quantity is None
                    assert result.unit is None
                    assert result.clarification is not None
                    assert (
                        "Conflicting" in result.clarification
                        or "conflicting" in result.clarification.lower()
                    )

    @pytest.mark.asyncio
    async def test_unknown_rule_result_preserves_llm(self, async_seeded_db):
        """If rules return UNKNOWN, valid LLM result should be preserved."""
        with patch("backend.agent.llm.LLMExtractor.is_configured") as mock_config:
            mock_config.return_value = True
            with patch("backend.agent.llm.LLMExtractor.extract") as mock_llm:
                mock_llm.return_value = ExtractedIntent(
                    intent=IntentType.RECORD_SALE,
                    product_name="Rice",
                    quantity=5.0,
                    unit="kg",
                    confidence=0.9,
                    missing_fields=[],
                    clarification=None,
                    extraction_method="llm",
                )

                with patch(
                    "backend.agent.rule_engine.RuleExtractor.extract_async"
                ) as mock_rules:
                    mock_rules.return_value = ExtractedIntent(
                        intent=IntentType.UNKNOWN,
                        confidence=0.1,
                        extraction_method="rules",
                    )

                    result = await extract_intent("sell 5 kg rice")
                    assert result.intent == IntentType.RECORD_SALE
                    assert result.extraction_method == "llm+rules"


class TestAmbiguityHandling:
    """Test ambiguity handling in extraction."""

    @pytest.mark.asyncio
    async def test_ambiguous_product_returns_clarification(self, async_seeded_db):
        """Ambiguous product should return clarification."""
        result = await extract_intent("Paanch kilo chawal ya aata")
        assert result.intent == IntentType.UNKNOWN
        assert result.clarification is not None
        assert result.product_name is None
        assert "product_name" in result.missing_fields


class TestPhase221Regressions:
    """Regression coverage for non-executable conflicts and unresolved products."""

    @pytest.mark.asyncio
    async def test_conflicting_intents_are_non_executable(self, async_seeded_db):
        with patch("backend.agent.llm.LLMExtractor.is_configured", return_value=True):  # noqa: SIM117
            with patch(
                "backend.agent.llm.LLMExtractor.extract",
                return_value=ExtractedIntent(
                    intent=IntentType.RECORD_SALE,
                    product_name="Rice",
                    quantity=5.0,
                    unit="kg",
                    confidence=0.9,
                    extraction_method="llm",
                ),
            ):
                with patch(
                    "backend.agent.rule_engine.RuleExtractor.extract_async",
                    return_value=ExtractedIntent(
                        intent=IntentType.ADD_STOCK,
                        product_name="Rice",
                        quantity=5.0,
                        unit="kg",
                        confidence=0.9,
                        extraction_method="rules",
                    ),
                ):
                    result = await extract_intent("sell 5 kg rice")
        assert result.intent == IntentType.UNKNOWN
        assert result.product_name is None
        assert result.quantity is None
        assert result.unit is None
        assert result.clarification

    @pytest.mark.asyncio
    async def test_conflicting_products_are_non_executable(self, async_seeded_db):
        with patch("backend.agent.llm.LLMExtractor.is_configured", return_value=True):  # noqa: SIM117
            with patch(
                "backend.agent.llm.LLMExtractor.extract",
                return_value=ExtractedIntent(
                    intent=IntentType.RECORD_SALE,
                    product_name="Rice",
                    quantity=5.0,
                    unit="kg",
                    confidence=0.9,
                    extraction_method="llm",
                ),
            ):
                with patch(
                    "backend.agent.rule_engine.RuleExtractor.extract_async",
                    return_value=ExtractedIntent(
                        intent=IntentType.RECORD_SALE,
                        product_name="Aata",
                        quantity=5.0,
                        unit="kg",
                        confidence=0.9,
                        extraction_method="rules",
                    ),
                ):
                    result = await extract_intent("sell 5 kg rice")
        assert result.intent == IntentType.UNKNOWN
        assert result.product_name is None
        assert result.quantity is None
        assert result.unit is None
        assert result.clarification

    @pytest.mark.asyncio
    async def test_known_and_unknown_alternative_stays_ambiguous(self, async_seeded_db):
        from backend.services.inventory import resolve_product_candidates

        result = await resolve_product_candidates("rice or mysterygrain")
        assert result.status == "AMBIGUOUS"
        assert result.product is None
        assert [candidate.name for candidate in result.candidates] == ["Rice"]

    @pytest.mark.asyncio
    async def test_multiple_known_products_stay_ambiguous(self, async_seeded_db):
        from backend.services.inventory import resolve_product_candidates

        result = await resolve_product_candidates("chawal aata")
        assert result.status == "AMBIGUOUS"
        assert result.product is None
        assert {candidate.name for candidate in result.candidates} == {"Rice", "Aata"}

    @pytest.mark.asyncio
    async def test_new_database_product_resolves_without_alias_catalogue(
        self, async_seeded_db
    ):
        from backend.database.db import get_database
        from backend.services.inventory import resolve_product_candidates

        db = get_database()
        await db.execute(
            """
            INSERT INTO products
            (name, hindi_name, category, quantity, unit, low_stock_threshold, selling_price)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("Brown Rice", "भूरा चावल", "Grains", 12.0, "kg", 2.0, 75.0),
        )
        result = await resolve_product_candidates("Brown Rice")
        assert result.status == "FOUND"
        assert result.product is not None
        assert result.product.name == "Brown Rice"

    @pytest.mark.asyncio
    async def test_multiword_product_name_resolves_exactly(self, async_seeded_db):
        from backend.database.db import get_database
        from backend.services.inventory import resolve_product_candidates

        db = get_database()
        await db.execute(
            """
            INSERT INTO products
            (name, hindi_name, category, quantity, unit, low_stock_threshold, selling_price)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("Brown Rice", "भूरा चावल", "Grains", 12.0, "kg", 2.0, 75.0),
        )
        result = await resolve_product_candidates("Brown Rice")
        assert result.status == "FOUND"
        assert result.product.name == "Brown Rice"

    @pytest.mark.asyncio
    async def test_rule_product_ambiguity_overrides_complete_llm_selection(
        self, async_seeded_db
    ):
        """A complete LLM result cannot bypass an ambiguity found in the utterance."""
        from backend.agent.schemas import ProductCandidate, ProductResolutionResult

        with patch("backend.agent.llm.LLMExtractor.is_configured", return_value=True):  # noqa: SIM117
            with patch(
                "backend.agent.llm.LLMExtractor.extract",
                return_value=ExtractedIntent(
                    intent=IntentType.RECORD_SALE,
                    product_name="Rice",
                    quantity=5.0,
                    unit="kg",
                    confidence=0.99,
                    extraction_method="llm",
                ),
            ):
                with patch(
                    "backend.agent.rule_engine.RuleExtractor.extract_async",
                    return_value=ExtractedIntent(
                        intent=IntentType.RECORD_SALE,
                        product_name=None,
                        quantity=5.0,
                        unit="kg",
                        confidence=0.5,
                        extraction_method="rules",
                        spoken_product_name="rice or aata",
                        product_resolution=ProductResolutionResult(
                            status="AMBIGUOUS",
                            candidates=[
                                ProductCandidate(name="Rice"),
                                ProductCandidate(name="Aata"),
                            ],
                            spoken_phrase="rice or aata",
                        ),
                    ),
                ):
                    result = await extract_intent("sell 5 kg rice or aata")
        assert result.intent == IntentType.UNKNOWN
        assert result.product_name is None
        assert result.quantity is None
        assert result.unit is None
        assert result.clarification is not None
        assert "Rice" in result.clarification
        assert "Aata" in result.clarification
