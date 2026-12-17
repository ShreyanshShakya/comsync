"""Number normalization tests."""

from backend.agent.numbers import (
    extract_all_numbers,
    extract_digits,
    extract_english_numbers,
    extract_hindi_numbers,
    is_valid_quantity,
    normalize_devanagari,
    normalize_number,
)


class TestDevanagariNormalization:
    """Test Devanagari digit conversion."""

    def test_single_digits(self):
        assert normalize_devanagari("५") == "5"
        assert normalize_devanagari("१०") == "10"
        assert normalize_devanagari("१००") == "100"

    def test_mixed_text(self):
        assert normalize_devanagari("५ kg चावल") == "5 kg चावल"
        assert normalize_devanagari("दस ५") == "दस 5"


class TestDigitExtraction:
    """Test numeric digit extraction."""

    def test_integers(self):
        assert extract_digits("5 kg") == [5.0]
        assert extract_digits("10") == [10.0]
        assert extract_digits("100 kg rice") == [100.0]

    def test_decimals(self):
        assert extract_digits("2.5 kg") == [2.5]
        assert extract_digits("3.14") == [3.14]

    def test_multiple(self):
        assert extract_digits("5 kg rice and 2 kg dal") == [5.0, 2.0]


class TestEnglishNumberExtraction:
    """Test English number word extraction."""

    def test_basic(self):
        assert extract_english_numbers("five kg") == [5.0]
        assert extract_english_numbers("ten") == [10.0]
        assert extract_english_numbers("one hundred") == [100.0]

    def test_compound(self):
        assert extract_english_numbers("twenty one") == [21.0]
        assert extract_english_numbers("fifty five") == [55.0]
        assert extract_english_numbers("ninety nine") == [99.0]

    def test_in_text(self):
        assert extract_english_numbers("sell five kg rice") == [5.0]
        assert extract_english_numbers("add ten kilo aata") == [10.0]


class TestHindiNumberExtraction:
    """Test Hindi transliterated number extraction."""

    def test_basic(self):
        assert extract_hindi_numbers("paanch kg") == [5.0]
        assert extract_hindi_numbers("dus") == [10.0]
        assert extract_hindi_numbers("sau") == [100.0]

    def test_teens(self):
        assert extract_hindi_numbers("gyarah") == [11.0]
        assert extract_hindi_numbers("pandrah") == [15.0]
        assert extract_hindi_numbers("unnis") == [19.0]

    def test_tens(self):
        assert extract_hindi_numbers("bees") == [20.0]
        assert extract_hindi_numbers("tees") == [30.0]
        assert extract_hindi_numbers("pachaas") == [50.0]

    def test_compound(self):
        assert extract_hindi_numbers("ikkis") == [21.0]
        assert extract_hindi_numbers("chaubis") == [24.0]
        assert extract_hindi_numbers("pachchis") == [25.0]

    def test_variations(self):
        assert extract_hindi_numbers("panch kg") == [5.0]  # common variation
        assert extract_hindi_numbers("chaar") == [4.0]

    def test_in_text(self):
        assert extract_hindi_numbers("paanch kilo chawal bike") == [5.0]
        assert extract_hindi_numbers("das packet maggi aaye") == [10.0]


class TestNormalizeNumber:
    """Test main normalize_number function."""

    def test_priority_digits(self):
        # Digits should win over words
        assert normalize_number("5 paanch") == 5.0
        assert normalize_number("10 dus") == 10.0

    def test_priority_english(self):
        # English words before Hindi
        assert normalize_number("five paanch") == 5.0

    def test_hindi(self):
        assert normalize_number("paanch kilo") == 5.0
        assert normalize_number("das") == 10.0
        assert normalize_number("bees") == 20.0
        assert normalize_number("pachaas") == 50.0
        assert normalize_number("sau") == 100.0

    def test_english(self):
        assert normalize_number("five") == 5.0
        assert normalize_number("twenty one") == 21.0
        assert normalize_number("hundred") == 100.0

    def test_devanagari(self):
        assert normalize_number("५") == 5.0
        assert normalize_number("१०") == 10.0

    def test_none(self):
        assert normalize_number("rice") is None
        assert normalize_number("kitna bacha") is None
        assert normalize_number("") is None


class TestExtractAllNumbers:
    """Test extracting all numbers in order."""

    def test_multiple(self):
        result = extract_all_numbers("5 kg rice and 2 kg dal")
        assert 5.0 in result
        assert 2.0 in result

    def test_mixed_types(self):
        result = extract_all_numbers("five kg and दस packet")
        assert 5.0 in result
        assert 10.0 in result


class TestIsValidQuantity:
    """Test quantity validation."""

    def test_valid(self):
        assert is_valid_quantity(1.0) is True
        assert is_valid_quantity(0.5) is True
        assert is_valid_quantity(100.0) is True

    def test_invalid(self):
        assert is_valid_quantity(0) is False
        assert is_valid_quantity(-5) is False
        assert is_valid_quantity(None) is False
