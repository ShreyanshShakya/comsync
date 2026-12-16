"""Rule-based intent extraction engine."""

import re
from typing import Optional, List, Tuple
from dataclasses import dataclass

from backend.agent.schemas import ExtractedIntent, IntentType, REQUIRED_FIELDS
from backend.agent.numbers import (
    normalize_number, is_valid_quantity
)
from backend.services.inventory import find_product_by_name


# Unit normalization mapping - ordered by specificity (longer first)
UNIT_ALIASES = {
    # Weight - longer forms first
    "kilograms": "kg", "kilogram": "kg", "kilos": "kg", "kilo": "kg", "kg": "kg",
    "grams": "g", "gram": "g", "g": "g",
    # Volume
    "litres": "litre", "liters": "litre", "litre": "litre", "liter": "litre", "l": "litre",
    "millilitres": "ml", "milliliters": "ml", "millilitre": "ml", "milliliter": "ml", "ml": "ml",
    # Count
    "packets": "packet", "packet": "packet", "packs": "packet", "pack": "packet",
    "pieces": "piece", "piece": "piece", "pcs": "piece",
}

# Build pattern with longer units first
UNIT_KEYS = sorted(UNIT_ALIASES.keys(), key=len, reverse=True)


@dataclass
class PatternMatch:
    intent: IntentType
    confidence: float
    matched_text: str


# Intent classification patterns (ordered by specificity - more specific first)
# DAILY_SUMMARY moved before RECORD_SALE to avoid generic word overlap
INTENT_PATTERNS = [
    # LOW_STOCK - must come before ADD_STOCK to avoid "stock" matching
    (IntentType.LOW_STOCK, [
        r"\b(low stock|kam stock|kam stock hai|threshold|reorder|restock needed|kam pad raha)\b",
    ], 0.95),
    
    # DAILY_SUMMARY - must come before RECORD_SALE to avoid "sales"/"becha"/"bechi" matching
    (IntentType.DAILY_SUMMARY, [
        r"\b(daily|summary|report|total|kamai|kamai hui|sale report)\b",
        r"\b(aaj ki sale|aaj kitna|today sale|today's sale|daily summary|today's report)\b",
    ], 0.95),
    
    # PURCHASE_REMINDER
    (IntentType.PURCHASE_REMINDER, [
        r"\b(remind|reminder|mangwana|mangwani|mangwana hai|mangwani hai|order|purchase|khareed|khareedna)\b",
        r"\b(reminder set|set reminder)\b",
    ], 0.95),
    
    # RECORD_SALE
    (IntentType.RECORD_SALE, [
        # "sell 5 kg rice", "5 kg rice sell karo"
        r"\b(sell|sold|bech|becho|bechna|bech diye|bech diya|bech di|bike|bika|bikna)\b",
        # "5 kg rice bech do"
        r"\b(bech do|bechna hai|bechna chahiye)\b",
    ], 0.95),
    
    # ADD_STOCK
    (IntentType.ADD_STOCK, [
        r"\b(add|add karo|add karna|stock|aaya|aayi|aaye|laaya|laayi|laaye|mangwaya|mangwai|mangwaye)\b",
        r"\b(stock add|inventory add|restock)\b",
    ], 0.95),
    
    # CHECK_STOCK - must come after LOW_STOCK to avoid "kam" matching LOW_STOCK
    (IntentType.CHECK_STOCK, [
        r"\b(kitna|kitni|how much|check|stock|balance|bacha|bacha hai|bachi hai|bachi|baaki|baaki hai)\b",
        r"\b(stock check|inventory check)\b",
        r"\b(kam hai|kam hai kya)\b",  # "cheeni kam hai kya"
    ], 0.90),
]


# Product stop words (words that are not product names)
STOP_WORDS = {
    "sell", "sold", "bech", "becho", "bechna", "bechna", "bech", "bike", "bika", "bikna",
    "add", "stock", "aaya", "aayi", "aaye", "laaya", "laayi", "laaye",
    "kitna", "kitni", "how", "much", "check", "stock", "balance", "bacha", "bachi", "baaki",
    "low", "threshold", "reorder", "restock", "daily", "aaj", "today",
    "summary", "report", "sales", "total", "kamai", "remind", "reminder",
    "mangwana", "mangwani", "order", "purchase", "khareed", "karo", "karna",
    "hai", "hain", "ho", "kya", "diye", "diya", "di", "chahiye",
    "do",  # "do" as verb in "bech do" - NOT a number here
    "is",  # "is" in "how much rice is left"
    "left",  # "left" in "how much rice is left"
    "kya",  # "kya" in "cheeni kam hai kya"
    "kam",  # "kam" in "cheeni kam hai kya"
    "kal",  # "kal" in "kal 10 kilo aata mangwana hai"
    "kg", "kilo", "kilogram", "kilograms", "g", "gram", "grams",
    "l", "litre", "liter", "litres", "liters", "ml", "millilitre", "milliliter",
    "packet", "packets", "pack", "packs", "piece", "pieces", "pcs",
    "the", "a", "an", "of", "for", "to", "in", "on", "at", "with", "and", "or",
    "some", "any", "all", "my", "our", "your", "his", "her", "their",
    "mujhe", "mujko", "mujhko", "mere", "hamare", "tumhare", "uske", "unke",
    "ke", "ka", "ki", "ko", "se", "mein", "par", "aur", "ya",
}


def normalize_unit(unit: str) -> Optional[str]:
    """Normalize unit to standard form."""
    return UNIT_ALIASES.get(unit.lower())


def extract_unit(text: str) -> Optional[str]:
    """Extract and normalize unit from text."""
    text_lower = text.lower()
    # Use the sorted keys (longest first) for matching
    for key in UNIT_KEYS:
        if re.search(r'\b' + re.escape(key) + r'\b', text_lower):
            return UNIT_ALIASES[key]
    return None


def _preprocess_for_number_extraction(text: str) -> str:
    """
    Preprocess text to remove words that could be confused as numbers
    when used as verbs (e.g., "do" in "bech do").
    """
    text_lower = text.lower()
    # Remove "do" when it follows transaction verbs
    text_lower = re.sub(r'\b(bech|karo|karo|add|sell|buy)\s+do\b', r'\1', text_lower)
    return text_lower


def extract_product_hint(text: str, quantity: Optional[float], unit: Optional[str]) -> str:
    """
    Extract product name hint by removing quantity, unit, and intent keywords.
    Returns the remaining text as product hint.
    """
    text = text.lower()
    
    # Remove quantity patterns
    text = re.sub(r'\b\d+(?:\.\d+)?\b', '', text)
    
    # Remove English number words (longer first)
    english_words = [
        "hundred", "ninety", "eighty", "seventy", "sixty", "fifty", "forty", "thirty", "twenty",
        "nineteen", "eighteen", "seventeen", "sixteen", "fifteen", "fourteen", "thirteen", "twelve", "eleven",
        "ten", "nine", "eight", "seven", "six", "five", "four", "three", "two", "one", "zero",
    ]
    for word in english_words:
        text = re.sub(r'\b' + re.escape(word) + r'\b', '', text)
    
    # Remove Hindi number words
    from backend.agent.numbers import HINDI_NUMBERS, HINDI_VARIATIONS
    all_hindi = list(HINDI_VARIATIONS.keys()) + list(HINDI_NUMBERS.keys())
    all_hindi.sort(key=len, reverse=True)
    for word in all_hindi:
        text = re.sub(r'\b' + re.escape(word) + r'\b', '', text)
    
    # Remove unit
    if unit:
        text = re.sub(r'\b' + re.escape(unit) + r'\b', '', text)
        # Also remove aliases
        for alias, std in UNIT_ALIASES.items():
            if std == unit:
                text = re.sub(r'\b' + re.escape(alias) + r'\b', '', text)
    
    # Remove stop words
    for stop in STOP_WORDS:
        text = re.sub(r'\b' + re.escape(stop) + r'\b', '', text)
    
    # Remove punctuation that might interfere with product matching
    text = re.sub(r'[?।!?,]', '', text)
    
    # Clean up
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'^[,\s]+|[,\s]+$', '', text)
    
    return text


def classify_intent(text: str) -> Tuple[IntentType, float]:
    """
    Classify intent based on pattern matching.
    Returns (intent_type, confidence).
    NO FALLBACK: Only explicit patterns classify intents.
    """
    text_lower = text.lower()
    
    for intent_type, patterns, base_confidence in INTENT_PATTERNS:
        for pattern in patterns:
            if re.search(pattern, text_lower):
                return intent_type, base_confidence
    
    return IntentType.UNKNOWN, 0.0


# Known products for sync resolution (mirrors Phase 1 database)
_SYNC_KNOWN_PRODUCTS = {
    "aata": "Aata", "atta": "Aata",
    "rice": "Rice", "chawal": "Rice", "chaawal": "Rice",
    "sugar": "Sugar", "cheeni": "Sugar", "chini": "Sugar",
    "milk": "Milk", "doodh": "Milk", "dudh": "Milk",
    "maggi": "Maggi",
    "biscuit": "Biscuit", "biskit": "Biscuit",
    "oil": "Oil", "tel": "Oil", "teil": "Oil",
    "salt": "Salt", "namak": "Salt",
    "tea": "Tea", "chai": "Tea", "chaay": "Tea",
    "soap": "Soap", "sabun": "Soap", "saabun": "Soap",
}


def resolve_product_sync(product_hint: str) -> Tuple[Optional[str], bool]:
    """
    Synchronous product resolution using known products dictionary.
    Returns (product_name, is_ambiguous).
    """
    if not product_hint or len(product_hint) < 2:
        return None, False
    
    hint_lower = product_hint.lower()
    
    # Direct match
    if hint_lower in _SYNC_KNOWN_PRODUCTS:
        return _SYNC_KNOWN_PRODUCTS[hint_lower], False
    
    # Partial match - find all matching products
    matches = []
    for key, value in _SYNC_KNOWN_PRODUCTS.items():
        if key in hint_lower or hint_lower in key:
            matches.append(value)
    
    # Remove duplicates
    matches = list(dict.fromkeys(matches))
    
    if len(matches) == 1:
        return matches[0], False
    elif len(matches) > 1:
        # Return ambiguous - don't pick first, return ambiguity
        return None, True
    
    return None, False


async def resolve_product(product_hint: str) -> Tuple[Optional[str], bool]:
    """
    Asynchronous product resolution using Phase 1's find_product_by_name.
    Returns (product_name, is_ambiguous).
    """
    if not product_hint or len(product_hint) < 2:
        return None, False
    
    # Use Phase 1's product resolution (supports English, Hindi, transliterated)
    product = await find_product_by_name(product_hint)
    if product:
        return product.name, False
    
    return None, False


def classify_intent(text: str) -> Tuple[IntentType, float]:
    """
    Classify intent based on pattern matching.
    Returns (intent_type, confidence).
    NO FALLBACK: Only explicit patterns classify intents.
    """
    text_lower = text.lower()
    
    for intent_type, patterns, base_confidence in INTENT_PATTERNS:
        for pattern in patterns:
            if re.search(pattern, text_lower):
                return intent_type, base_confidence
    
    return IntentType.UNKNOWN, 0.0


def calculate_confidence(
    intent: IntentType,
    product_name: Optional[str],
    quantity: Optional[float],
    unit: Optional[str],
    is_ambiguous: bool
) -> float:
    """Calculate overall confidence score."""
    if intent == IntentType.UNKNOWN:
        return 0.0
    
    # Base confidence per intent type
    base_confidence = {
        IntentType.LOW_STOCK: 0.95,
        IntentType.DAILY_SUMMARY: 0.95,
        IntentType.PURCHASE_REMINDER: 0.95,
        IntentType.RECORD_SALE: 0.95,
        IntentType.ADD_STOCK: 0.95,
        IntentType.CHECK_STOCK: 0.95,
    }.get(intent, 0.5)
    
    confidence = base_confidence
    
    # Product
    if not product_name:
        # LOW_STOCK and DAILY_SUMMARY don't need product
        if intent not in [IntentType.LOW_STOCK, IntentType.DAILY_SUMMARY]:
            confidence -= 0.4
    elif is_ambiguous:
        confidence -= 0.2
    
    # Quantity
    if not is_valid_quantity(quantity):
        if intent in [IntentType.RECORD_SALE, IntentType.ADD_STOCK, IntentType.PURCHASE_REMINDER]:
            confidence -= 0.15  # Reduced penalty
    
    # Unit (required for sale/stock)
    if intent in [IntentType.RECORD_SALE, IntentType.ADD_STOCK]:
        if not unit:
            confidence -= 0.15  # Reduced penalty
        elif unit not in UNIT_ALIASES.values():
            confidence -= 0.2
    
    return max(0.0, min(1.0, confidence))


def generate_clarification(
    intent: IntentType,
    product_name: Optional[str],
    quantity: Optional[float],
    unit: Optional[str],
    is_ambiguous: bool,
    spoken_product: Optional[str] = None
) -> Optional[str]:
    """Generate clarification message for missing/ambiguous info."""
    if intent == IntentType.UNKNOWN:
        return "I didn't understand that. Please try again with a clear command like 'sell 5 kg rice' or 'add 10 kg aata'."
    
    missing = []
    
    if not product_name:
        if spoken_product:
            missing.append(f"product '{spoken_product}' not found")
        else:
            missing.append("product name")
    elif is_ambiguous:
        missing.append(f"which product (did you mean '{spoken_product}'?)")
    
    if intent in [IntentType.RECORD_SALE, IntentType.ADD_STOCK, IntentType.PURCHASE_REMINDER]:
        if not is_valid_quantity(quantity):
            missing.append("quantity")
        if not unit and intent != IntentType.PURCHASE_REMINDER:
            missing.append("unit (kg, litre, packet, etc.)")
    
    if not missing:
        return None
    
    if intent == IntentType.RECORD_SALE:
        return f"To record a sale, I need: {', '.join(missing)}. Example: 'sell 5 kg rice'"
    elif intent == IntentType.ADD_STOCK:
        return f"To add stock, I need: {', '.join(missing)}. Example: 'add 10 kg aata'"
    elif intent == IntentType.CHECK_STOCK:
        return f"To check stock, I need the product name. Example: 'how much rice left'"
    elif intent == IntentType.PURCHASE_REMINDER:
        return f"To create a reminder, I need: {', '.join(missing)}. Example: 'remind me to order 10 kg aata'"
    elif intent == IntentType.LOW_STOCK:
        return None  # No extra info needed
    elif intent == IntentType.DAILY_SUMMARY:
        return None  # No extra info needed
    
    return f"Missing: {', '.join(missing)}"


class RuleExtractor:
    """Rule-based intent extractor."""
    
    async def extract_async(self, text: str) -> ExtractedIntent:
        """Extract intent from text using rules (async version with DB lookup)."""
        if not text or not text.strip():
            return ExtractedIntent(
                intent=IntentType.UNKNOWN,
                confidence=0.0,
                clarification="Empty message",
            )
        
        # Classify intent first (on original text)
        intent, base_conf = classify_intent(text)
        
        # Preprocess text for number extraction (handle "do" as verb)
        text_for_numbers = _preprocess_for_number_extraction(text)
        
        # Extract quantity from preprocessed text
        quantity = normalize_number(text_for_numbers)
        
        # Extract unit from original text
        unit = extract_unit(text)
        
        # Extract product hint from original text
        product_hint = extract_product_hint(text, quantity, unit)
        
        # Resolve product using Phase 1 service (async)
        product_name, is_ambiguous = await resolve_product(product_hint)
        
        # Calculate confidence
        confidence = calculate_confidence(intent, product_name, quantity, unit, is_ambiguous)
        
        # Generate clarification if needed
        clarification = None
        if confidence < 0.9 or intent == IntentType.UNKNOWN or not product_name or is_ambiguous:
            clarification = generate_clarification(
                intent, product_name, quantity, unit, is_ambiguous, product_hint
            )
        
        # Check required fields - include product_name for ambiguous products even for UNKNOWN intent
        required = REQUIRED_FIELDS.get(intent, [])
        # For ambiguous products with UNKNOWN intent, still check product_name
        if is_ambiguous and intent == IntentType.UNKNOWN:
            required = list(required) + ["product_name"]
        
        missing = []
        for field in required:
            if field == "product_name" and not product_name:
                missing.append(field)
            elif field == "quantity" and not is_valid_quantity(quantity):
                missing.append(field)
            elif field == "unit" and not unit:
                missing.append(field)
        
        # For ambiguous products, still return the intent but with clarification
        # Don't downgrade to UNKNOWN
        
        return ExtractedIntent(
            intent=intent,
            product_name=product_name,
            quantity=quantity,
            unit=unit,
            confidence=confidence,
            missing_fields=missing,
            clarification=clarification,
            extraction_method="rules",
            spoken_product_name=product_hint if product_hint else None,
        )
    
    def extract_sync(self, text: str) -> ExtractedIntent:
        """Extract intent from text using rules (sync version with in-memory lookup)."""
        if not text or not text.strip():
            return ExtractedIntent(
                intent=IntentType.UNKNOWN,
                confidence=0.0,
                clarification="Empty message",
            )
        
        # Classify intent first (on original text)
        intent, base_conf = classify_intent(text)
        
        # Preprocess text for number extraction (handle "do" as verb)
        text_for_numbers = _preprocess_for_number_extraction(text)
        
        # Extract quantity from preprocessed text
        quantity = normalize_number(text_for_numbers)
        
        # Extract unit from original text
        unit = extract_unit(text)
        
        # Extract product hint from original text
        product_hint = extract_product_hint(text, quantity, unit)
        
        # Resolve product using sync lookup
        product_name, is_ambiguous = resolve_product_sync(product_hint)
        
        # Calculate confidence
        confidence = calculate_confidence(intent, product_name, quantity, unit, is_ambiguous)
        
        # Generate clarification if needed
        clarification = None
        if confidence < 0.9 or intent == IntentType.UNKNOWN or not product_name or is_ambiguous:
            clarification = generate_clarification(
                intent, product_name, quantity, unit, is_ambiguous, product_hint
            )
        
        # Check required fields - include product_name for ambiguous products even for UNKNOWN intent
        required = REQUIRED_FIELDS.get(intent, [])
        # For ambiguous products with UNKNOWN intent, still check product_name
        if is_ambiguous and intent == IntentType.UNKNOWN:
            required = list(required) + ["product_name"]
        
        missing = []
        for field in required:
            if field == "product_name" and not product_name:
                missing.append(field)
            elif field == "quantity" and not is_valid_quantity(quantity):
                missing.append(field)
            elif field == "unit" and not unit:
                missing.append(field)
        
        # For ambiguous products, still return the intent but with clarification
        # Don't downgrade to UNKNOWN
        
        return ExtractedIntent(
            intent=intent,
            product_name=product_name,
            quantity=quantity,
            unit=unit,
            confidence=confidence,
            missing_fields=missing,
            clarification=clarification,
            extraction_method="rules",
            spoken_product_name=product_hint if product_hint else None,
        )


# Unit aliases for normalization
UNIT_ALIASES = {
    # Weight - longer forms first
    "kilograms": "kg", "kilogram": "kg", "kilos": "kg", "kilo": "kg", "kg": "kg",
    "grams": "g", "gram": "g", "g": "g",
    # Volume
    "litres": "litre", "liters": "litre", "litre": "litre", "liter": "litre", "l": "litre",
    "millilitres": "ml", "milliliters": "ml", "millilitre": "ml", "milliliter": "ml", "ml": "ml",
    # Count
    "packets": "packet", "packet": "packet", "packs": "packet", "pack": "packet",
    "pieces": "piece", "piece": "piece", "pcs": "piece",
}

# Build pattern with longer units first
UNIT_KEYS = sorted(UNIT_ALIASES.keys(), key=len, reverse=True)


# Product stop words (words that are not product names)
STOP_WORDS = {
    "sell", "sold", "bech", "becho", "bechna", "bechna", "bech", "bike", "bika", "bikna",
    "add", "stock", "aaya", "aayi", "aaye", "laaya", "laayi", "laaye",
    "kitna", "kitni", "how", "much", "check", "stock", "balance", "bacha", "bachi", "baaki",
    "low", "threshold", "reorder", "restock", "daily", "aaj", "today",
    "summary", "report", "sales", "total", "kamai", "remind", "reminder",
    "mangwana", "mangwani", "order", "purchase", "khareed", "karo", "karna",
    "hai", "hain", "ho", "kya", "diye", "diya", "di", "chahiye",
    "do",  # "do" as verb in "bech do" - NOT a number here
    "is",  # "is" in "how much rice is left"
    "left",  # "left" in "how much rice is left"
    "kya",  # "kya" in "cheeni kam hai kya"
    "kam",  # "kam" in "cheeni kam hai kya"
    "kal",  # "kal" in "kal 10 kilo aata mangwana hai"
    "kg", "kilo", "kilogram", "kilograms", "g", "gram", "grams",
    "l", "litre", "liter", "litres", "liters", "ml", "millilitre", "milliliter",
    "packet", "packets", "pack", "packs", "piece", "pieces", "pcs",
    "the", "a", "an", "of", "for", "to", "in", "on", "at", "with", "and", "or",
    "some", "any", "all", "my", "our", "your", "his", "her", "their",
    "mujhe", "mujko", "mujhko", "mere", "hamare", "tumhare", "uske", "unke",
    "ke", "ka", "ki", "ko", "se", "mein", "par", "aur", "ya",
}


def normalize_unit(unit: str) -> Optional[str]:
    """Normalize unit to standard form."""
    return UNIT_ALIASES.get(unit.lower())


def extract_unit(text: str) -> Optional[str]:
    """Extract and normalize unit from text."""
    text_lower = text.lower()
    # Use the sorted keys (longest first) for matching
    for key in UNIT_KEYS:
        if re.search(r'\b' + re.escape(key) + r'\b', text_lower):
            return UNIT_ALIASES[key]
    return None


def _preprocess_for_number_extraction(text: str) -> str:
    """
    Preprocess text to remove words that could be confused as numbers
    when used as verbs (e.g., "do" in "bech do").
    """
    text_lower = text.lower()
    # Remove "do" when it follows transaction verbs
    text_lower = re.sub(r'\b(bech|karo|karo|add|sell|buy)\s+do\b', r'\1', text_lower)
    return text_lower