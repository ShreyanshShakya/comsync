"""Rule engine intent extraction tests."""

from backend.agent.extractor import extract_intent_sync
from backend.agent.rule_engine import classify_intent, extract_unit, normalize_unit
from backend.agent.schemas import IntentType


class TestUnitNormalization:
    """Test unit extraction and normalization."""

    def test_weight_units(self):
        assert normalize_unit("kg") == "kg"
        assert normalize_unit("kilo") == "kg"
        assert normalize_unit("kilogram") == "kg"
        assert normalize_unit("KILOGRAMS") == "kg"
        assert normalize_unit("g") == "g"
        assert normalize_unit("gram") == "g"
        assert normalize_unit("grams") == "g"

    def test_volume_units(self):
        assert normalize_unit("l") == "litre"
        assert normalize_unit("litre") == "litre"
        assert normalize_unit("liter") == "litre"
        assert normalize_unit("ml") == "ml"
        assert normalize_unit("millilitre") == "ml"

    def test_count_units(self):
        assert normalize_unit("packet") == "packet"
        assert normalize_unit("packets") == "packet"
        assert normalize_unit("pack") == "packet"
        assert normalize_unit("piece") == "piece"
        assert normalize_unit("pieces") == "piece"
        assert normalize_unit("pcs") == "piece"

    def test_unknown(self):
        assert normalize_unit("unknown") is None
        assert normalize_unit("box") is None

    def test_extract_from_text(self):
        assert extract_unit("5 kg rice") == "kg"
        assert extract_unit("10 litre milk") == "litre"
        assert extract_unit("20 packet maggi") == "packet"
        assert extract_unit("sell 5 kg") == "kg"
        assert extract_unit("no unit here") is None


class TestIntentClassification:
    """Test intent classification."""

    def test_record_sale_english(self):
        intent, conf = classify_intent("sell 5 kg rice")
        assert intent == IntentType.RECORD_SALE
        assert conf >= 0.8

    def test_record_sale_hindi(self):
        intent, conf = classify_intent("paanch kilo chawal bike")
        assert intent == IntentType.RECORD_SALE
        assert conf >= 0.8

    def test_record_sale_hinglish(self):
        intent, conf = classify_intent("10 packet maggi bech do")
        assert intent == IntentType.RECORD_SALE
        assert conf >= 0.8

    def test_add_stock_english(self):
        intent, conf = classify_intent("add 10 kg aata")
        assert intent == IntentType.ADD_STOCK
        assert conf >= 0.8

    def test_add_stock_hindi(self):
        intent, conf = classify_intent("chawal ke das packet aaye hain")
        assert intent == IntentType.ADD_STOCK
        assert conf >= 0.8

    def test_add_stock_hinglish(self):
        intent, conf = classify_intent("stock add karo 5 litre doodh")
        assert intent == IntentType.ADD_STOCK
        assert conf >= 0.8

    def test_check_stock_english(self):
        intent, conf = classify_intent("how much rice is left")
        assert intent == IntentType.CHECK_STOCK
        assert conf >= 0.7

    def test_check_stock_hindi(self):
        intent, conf = classify_intent("kitna doodh bacha hai")
        assert intent == IntentType.CHECK_STOCK
        assert conf >= 0.7

    def test_check_stock_hinglish(self):
        intent, conf = classify_intent("cheeni kam hai kya")
        assert intent == IntentType.CHECK_STOCK
        assert conf >= 0.7

    def test_low_stock(self):
        intent, conf = classify_intent("low stock products batao")
        assert intent == IntentType.LOW_STOCK
        assert conf >= 0.7

    def test_daily_summary_english(self):
        intent, conf = classify_intent("today's sales report")
        assert intent == IntentType.DAILY_SUMMARY
        assert conf >= 0.7

    def test_daily_summary_short_today_sales(self):
        intent, conf = classify_intent("today sales")
        assert intent == IntentType.DAILY_SUMMARY
        assert conf >= 0.7

    def test_daily_summary_hindi(self):
        intent, conf = classify_intent("aaj ki sale batao")
        assert intent == IntentType.DAILY_SUMMARY
        assert conf >= 0.7

    def test_daily_summary_hinglish(self):
        intent, conf = classify_intent("aaj kitni kamai hui")
        assert intent == IntentType.DAILY_SUMMARY
        assert conf >= 0.7

    def test_purchase_reminder(self):
        intent, conf = classify_intent("kal 10 kilo aata mangwana hai")
        assert intent == IntentType.PURCHASE_REMINDER
        assert conf >= 0.7

    def test_unknown(self):
        intent, conf = classify_intent("tell me a joke")
        assert intent == IntentType.UNKNOWN
        assert conf == 0.0


class TestRuleExtractor:
    """Test full rule-based extraction."""

    def test_record_sale_complete(self):
        """Sell 5 kg rice - all fields present."""
        result = extract_intent_sync("sell 5 kg rice")
        assert result.intent == IntentType.RECORD_SALE
        assert result.product_name == "Rice"
        assert result.quantity == 5.0
        assert result.unit == "kg"
        assert result.confidence >= 0.9
        assert result.missing_fields == []
        assert result.clarification is None

    def test_record_sale_hindi(self):
        """Paanch kilo chawal bike."""
        result = extract_intent_sync("paanch kilo chawal bike")
        assert result.intent == IntentType.RECORD_SALE
        assert result.product_name == "Rice"
        assert result.quantity == 5.0
        assert result.unit == "kg"
        assert result.confidence >= 0.9

    def test_record_sale_hinglish(self):
        """10 packet maggi bech do."""
        result = extract_intent_sync("10 packet maggi bech do")
        assert result.intent == IntentType.RECORD_SALE
        assert result.product_name == "Maggi"
        assert result.quantity == 10.0
        assert result.unit == "packet"
        assert result.confidence >= 0.8

    def test_add_stock_complete(self):
        """Add 10 kg aata."""
        result = extract_intent_sync("add 10 kg aata")
        assert result.intent == IntentType.ADD_STOCK
        assert result.product_name == "Aata"
        assert result.quantity == 10.0
        assert result.unit == "kg"
        assert result.confidence >= 0.9

    def test_add_stock_hindi(self):
        """Chawal ke das packet aaye hain."""
        result = extract_intent_sync("chawal ke das packet aaye hain")
        assert result.intent == IntentType.ADD_STOCK
        assert result.product_name == "Rice"
        assert result.quantity == 10.0
        assert result.unit == "packet"

    def test_check_stock_english(self):
        """How much rice is left?"""
        result = extract_intent_sync("how much rice is left")
        assert result.intent == IntentType.CHECK_STOCK
        assert result.product_name == "Rice"
        assert result.quantity is None
        assert result.unit is None
        assert result.confidence >= 0.8

    def test_check_stock_hindi(self):
        """Kitna doodh bacha hai?"""
        result = extract_intent_sync("kitna doodh bacha hai")
        assert result.intent == IntentType.CHECK_STOCK
        assert result.product_name == "Milk"
        assert result.confidence >= 0.8

    def test_check_stock_hinglish(self):
        """Cheeni kam hai kya?"""
        result = extract_intent_sync("cheeni kam hai kya")
        assert result.intent == IntentType.CHECK_STOCK
        assert result.product_name == "Sugar"
        assert result.confidence >= 0.7

    def test_low_stock(self):
        """Low stock products batao."""
        result = extract_intent_sync("low stock products batao")
        assert result.intent == IntentType.LOW_STOCK
        assert result.product_name is None
        assert result.confidence >= 0.8

    def test_daily_summary_english(self):
        """Today's sales report."""
        result = extract_intent_sync("today's sales report")
        assert result.intent == IntentType.DAILY_SUMMARY
        assert result.confidence >= 0.8

    def test_daily_summary_hindi(self):
        """Aaj ki sale batao."""
        result = extract_intent_sync("aaj ki sale batao")
        assert result.intent == IntentType.DAILY_SUMMARY
        assert result.confidence >= 0.8

    def test_daily_summary_hinglish(self):
        """Aaj kitni kamai hui?"""
        result = extract_intent_sync("aaj kitni kamai hui")
        assert result.intent == IntentType.DAILY_SUMMARY
        assert result.confidence >= 0.7

    def test_purchase_reminder(self):
        """Kal 10 kilo aata mangwana hai."""
        result = extract_intent_sync("kal 10 kilo aata mangwana hai")
        assert result.intent == IntentType.PURCHASE_REMINDER
        assert result.product_name == "Aata"
        assert result.quantity == 10.0
        assert result.unit == "kg"
        assert result.confidence >= 0.8


class TestMissingFields:
    """Test clarification for missing fields."""

    def test_missing_quantity(self):
        """Chawal bech do - no quantity."""
        result = extract_intent_sync("chawal bech do")
        assert result.intent == IntentType.RECORD_SALE
        assert result.product_name == "Rice"
        # "do" is a verb here, not a number - quantity should be None
        assert result.quantity is None
        assert "quantity" in result.missing_fields
        assert result.clarification is not None
        assert result.confidence < 0.9

    def test_missing_product(self):
        """10 kilo bech do - no product."""
        result = extract_intent_sync("10 kilo bech do")
        assert result.intent == IntentType.RECORD_SALE
        assert result.product_name is None
        assert result.quantity == 10.0
        assert "product_name" in result.missing_fields
        assert result.clarification is not None

    def test_missing_unit_for_sale(self):
        """Sell 5 rice - no unit."""
        result = extract_intent_sync("sell 5 rice")
        assert result.intent == IntentType.RECORD_SALE
        assert "unit" in result.missing_fields
        assert result.clarification is not None

    def test_missing_product_for_check(self):
        """Kitna bacha hai - no product."""
        result = extract_intent_sync("kitna bacha hai")
        assert result.intent == IntentType.CHECK_STOCK
        assert result.product_name is None
        assert "product_name" in result.missing_fields

    def test_add_stock_missing_fields(self):
        """Add stock - missing product and quantity."""
        result = extract_intent_sync("add stock")
        assert result.intent == IntentType.ADD_STOCK
        assert "product_name" in result.missing_fields
        assert "quantity" in result.missing_fields


class TestAmbiguousProducts:
    """Test ambiguous product handling."""

    def test_ambiguous_chawal_ya_aata(self):
        """Paanch kilo chawal ya aata? - ambiguous product, no explicit verb."""
        result = extract_intent_sync("paanch kilo chawal ya aata")
        # No explicit verb (bech/sell/add) - should be UNKNOWN with clarification
        assert result.intent == IntentType.UNKNOWN
        assert result.quantity == 5.0
        assert result.unit == "kg"
        # Product should be unresolved due to ambiguity
        assert result.product_name is None
        assert "product_name" in result.missing_fields
        assert result.clarification is not None


class TestUnknownIntent:
    """Test unknown/unsupported intents."""

    def test_tell_joke(self):
        result = extract_intent_sync("tell me a joke")
        assert result.intent == IntentType.UNKNOWN
        assert result.confidence < 0.5

    def test_greeting(self):
        result = extract_intent_sync("hello")
        assert result.intent == IntentType.UNKNOWN

    def test_weather(self):
        result = extract_intent_sync("weather today")
        assert result.intent == IntentType.UNKNOWN


class TestConfidenceLevels:
    """Test confidence scoring."""

    def test_high_confidence(self):
        result = extract_intent_sync("sell 5 kg rice")
        assert result.confidence >= 0.9

    def test_medium_confidence_missing_qty(self):
        result = extract_intent_sync("chawal bech do")
        assert 0.6 <= result.confidence < 0.9

    def test_low_confidence_unknown(self):
        result = extract_intent_sync("tell me a joke")
        assert result.confidence < 0.6
