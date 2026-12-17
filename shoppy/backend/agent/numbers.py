"""Hindi, Hinglish, and English number normalization (1-100)."""

import re

# Devanagari digits
DEVANAGARI_DIGITS = {
    "०": "0",
    "१": "1",
    "२": "2",
    "३": "3",
    "४": "4",
    "५": "5",
    "६": "6",
    "७": "7",
    "८": "8",
    "९": "9",
}

# Devanagari number words
DEVANAGARI_NUMBERS = {
    "शून्य": 0,
    "एक": 1,
    "दो": 2,
    "तीन": 3,
    "चार": 4,
    "पांच": 5,
    "छह": 6,
    "सात": 7,
    "आठ": 8,
    "नौ": 9,
    "दस": 10,
    "ग्यारह": 11,
    "बारह": 12,
    "तेरह": 13,
    "चौदह": 14,
    "पंद्रह": 15,
    "सोलह": 16,
    "सत्रह": 17,
    "अठारह": 18,
    "उन्नीस": 19,
    "बीस": 20,
    "इक्कीस": 21,
    "बाईस": 22,
    "तेईस": 23,
    "चौबीस": 24,
    "पच्चीस": 25,
    "छब्बीस": 26,
    "सत्ताईस": 27,
    "अट्ठाईस": 28,
    "उनतीस": 29,
    "तीस": 30,
    "इकतीस": 31,
    "बत्तीस": 32,
    "तैंतीस": 33,
    "चौंतीस": 34,
    "पैंतीस": 35,
    "छत्तीस": 36,
    "सैंतीस": 37,
    "अड़तीस": 38,
    "उनतालीस": 39,
    "चालीस": 40,
    "इकतालीस": 41,
    "बयालीस": 42,
    "तैंतालीस": 43,
    "चवालीस": 44,
    "पैंतालीस": 45,
    "छियालीस": 46,
    "सैंतालीस": 47,
    "अड़तालीस": 48,
    "उनचास": 49,
    "पचास": 50,
    "इकावन": 51,
    "बावन": 52,
    "तिरपन": 53,
    "चौवन": 54,
    "पचपन": 55,
    "छप्पन": 56,
    "सत्तावन": 57,
    "अट्ठावन": 58,
    "उनसठ": 59,
    "साठ": 60,
    "इकसठ": 61,
    "बासठ": 62,
    "तिरसठ": 63,
    "चौंसठ": 64,
    "पैंसठ": 65,
    "छियासठ": 66,
    "सड़सठ": 67,
    "अड़सठ": 68,
    "उनहत्तर": 69,
    "सत्तर": 70,
    "इकहत्तर": 71,
    "बहत्तर": 72,
    "तिहत्तर": 73,
    "चौहत्तर": 74,
    "पचहत्तर": 75,
    "छिहत्तर": 76,
    "सत्तहत्तर": 77,
    "अठहत्तर": 78,
    "उनासी": 79,
    "अस्सी": 80,
    "इक्यासी": 81,
    "बयासी": 82,
    "तिरासी": 83,
    "चौरासी": 84,
    "पचासी": 85,
    "छियासी": 86,
    "सत्तासी": 87,
    "अट्ठासी": 88,
    "नवासी": 89,
    "नब्बे": 90,
    "इक्यानबे": 91,
    "बानबे": 92,
    "तिरानबे": 93,
    "चौरानबे": 94,
    "पचानबे": 95,
    "छियानबे": 96,
    "सत्तानबे": 97,
    "अट्ठानबे": 98,
    "निन्यानबे": 99,
    "सौ": 100,
}

# Devanagari digits
DEVANAGARI_DIGITS = {
    "०": "0",
    "१": "1",
    "२": "2",
    "३": "3",
    "४": "4",
    "५": "5",
    "६": "6",
    "७": "7",
    "८": "8",
    "९": "9",
}

# Hindi number words (transliterated) - 1 to 100
HINDI_NUMBERS = {
    # 1-10
    "ek": 1,
    "do": 2,
    "teen": 3,
    "chaar": 4,
    "paanch": 5,
    "chhah": 6,
    "saat": 7,
    "aath": 8,
    "nau": 9,
    "dus": 10,
    # 11-19
    "gyarah": 11,
    "barah": 12,
    "terah": 13,
    "chaudah": 14,
    "pandrah": 15,
    "solah": 16,
    "satrah": 17,
    "atharah": 18,
    "unnis": 19,
    # 20-29
    "bees": 20,
    "ikkis": 21,
    "baais": 22,
    "teis": 23,
    "chaubis": 24,
    "pachchis": 25,
    "chhabbis": 26,
    "sattais": 27,
    "athais": 28,
    "unntis": 29,
    # 30-39
    "tees": 30,
    "ikttis": 31,
    "battis": 32,
    "teyntis": 33,
    "chautis": 34,
    "paintis": 35,
    "chhattis": 36,
    "saintis": 37,
    "artis": 38,
    "untalis": 39,
    # 40-49
    "chaalis": 40,
    "ikttalis": 41,
    "bayalis": 42,
    "tratalis": 43,
    "chavalis": 44,
    "paintalis": 45,
    "chhiyalis": 46,
    "saintalis": 47,
    "artalis": 48,
    "unchaas": 49,
    # 50-59
    "pachaas": 50,
    "ikyaavan": 51,
    "baavan": 52,
    "tirpan": 53,
    "chauvan": 54,
    "pachpan": 55,
    "chhappan": 56,
    "sattavan": 57,
    "athavan": 58,
    "unsath": 59,
    # 60-69
    "saath": 60,
    "iksaath": 61,
    "baasaath": 62,
    "trisaath": 63,
    "chaursaath": 64,
    "painsaath": 65,
    "chhiyasaath": 66,
    "satsaath": 67,
    "arsath": 68,
    "unhattar": 69,
    # 70-79
    "sattar": 70,
    "ikhattar": 71,
    "behattar": 72,
    "tehattar": 73,
    "chauhattar": 74,
    "pachhattar": 75,
    "chhihattar": 76,
    "sathattar": 77,
    "athattar": 78,
    "unaasi": 79,
    # 80-89
    "assi": 80,
    "ikyaasi": 81,
    "bayasi": 82,
    "tiraasi": 83,
    "chauraasi": 84,
    "pachaasi": 85,
    "chhiyaasi": 86,
    "sattasi": 87,
    "athasi": 88,
    "navasi": 89,
    # 90-99
    "nabbe": 90,
    "ikyaanve": 91,
    "baavanve": 92,
    "tiraanve": 93,
    "chauraanve": 94,
    "pachaanve": 95,
    "chhiyanve": 96,
    "sattaanve": 97,
    "athaanve": 98,
    "ninyanve": 99,
    # 100
    "sau": 100,
}

# Common spelling variations - map to canonical form
HINDI_VARIATIONS = {
    "panch": "paanch",
    "chaar": "chaar",  # "chaar" is the canonical form
    "char": "chaar",
    "chah": "chhah",
    "sat": "saat",
    "ath": "aath",
    "nau": "nao",
    "das": "dus",
    "gyara": "gyarah",
    "bara": "barah",
    "tera": "terah",
    "chauda": "chaudah",
    "pandra": "pandrah",
    "sola": "solah",
    "satra": "satrah",
    "athara": "atharah",
    "unis": "unnis",
    "bis": "bees",
    "ikkis": "ikkis",
    "ikis": "ikkis",
    "bais": "baais",
    "teis": "teis",
    "chaubis": "chaubis",
    "pachis": "pachchis",
    "chhabis": "chhabbis",
    "sattas": "sattais",
    "athas": "athais",
    "untis": "unntis",
    "tis": "tees",
    "ikttis": "ikttis",
    "battis": "battis",
    "tentis": "teyntis",
    "chautis": "chautis",
    "pantis": "paintis",
    "chhatis": "chhattis",
    "saintis": "saintis",
    "atis": "artis",
    "untalis": "untalis",
    "chalis": "chaalis",
    "ikttalis": "ikttalis",
    "bayalis": "bayalis",
    "tratalis": "tratalis",
    "chavalis": "chavalis",
    "paintalis": "paintalis",
    "chhiyalis": "chhiyalis",
    "saintalis": "saintalis",
    "artalis": "artalis",
    "unchaas": "unchaas",
    "pachas": "pachaas",
    "ikyaavan": "ikyaavan",
    "baavan": "baavan",
    "tirpan": "tirpan",
    "chauvan": "chauvan",
    "pachpan": "pachpan",
    "chhappan": "chhappan",
    "sattavan": "sattavan",
    "athavan": "athavan",
    "unsath": "unsath",
    "sath": "saath",
    "iksaath": "iksaath",
    "baasaath": "baasaath",
    "trisaath": "trisaath",
    "chaursaath": "chaursaath",
    "painsaath": "painsaath",
    "chhiyasaath": "chhiyasaath",
    "satsaath": "satsaath",
    "arsath": "arsath",
    "unhattar": "unhattar",
    "sattar": "sattar",
    "ikhattar": "ikhattar",
    "behattar": "behattar",
    "tehattar": "tehattar",
    "chauhattar": "chauhattar",
    "pachhattar": "pachhattar",
    "chhihattar": "chhihattar",
    "sathattar": "sathattar",
    "athattar": "athattar",
    "unaasi": "unaasi",
    "assi": "assi",
    "ikyaasi": "ikyaasi",
    "bayasi": "bayasi",
    "tiraasi": "tiraasi",
    "chauraasi": "chauraasi",
    "pachaasi": "pachaasi",
    "chhiyaasi": "chhiyaasi",
    "sattasi": "sattasi",
    "athasi": "athasi",
    "navasi": "navasi",
    "nabbe": "nabbe",
    "ikyaanve": "ikyaanve",
    "baavanve": "baavanve",
    "tiraanve": "tiraanve",
    "chauraanve": "chauraanve",
    "pachaanve": "pachaanve",
    "chhiyanve": "chhiyanve",
    "sattaanve": "sattaanve",
    "athaanve": "athaanve",
    "ninyanve": "ninyanve",
    "so": "sau",
}

# English number words
ENGLISH_NUMBERS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "hundred": 100,
}

# Compound numbers (21-99) + hundreds - FIXED: twenty eight = 28 (was 27)
ENGLISH_COMPOUNDS = {
    "one hundred": 100,
    "twenty one": 21,
    "twenty two": 22,
    "twenty three": 23,
    "twenty four": 24,
    "twenty five": 25,
    "twenty six": 26,
    "twenty seven": 27,
    "twenty eight": 28,
    "twenty nine": 29,
    "thirty one": 31,
    "thirty two": 32,
    "thirty three": 33,
    "thirty four": 34,
    "thirty five": 35,
    "thirty six": 36,
    "thirty seven": 37,
    "thirty eight": 38,
    "thirty nine": 39,
    "forty one": 41,
    "forty two": 42,
    "forty three": 43,
    "forty four": 44,
    "forty five": 45,
    "forty six": 46,
    "forty seven": 47,
    "forty eight": 48,
    "forty nine": 49,
    "fifty one": 51,
    "fifty two": 52,
    "fifty three": 53,
    "fifty four": 54,
    "fifty five": 55,
    "fifty six": 56,
    "fifty seven": 57,
    "fifty eight": 58,
    "fifty nine": 59,
    "sixty one": 61,
    "sixty two": 62,
    "sixty three": 63,
    "sixty four": 64,
    "sixty five": 65,
    "sixty six": 66,
    "sixty seven": 67,
    "sixty eight": 68,
    "sixty nine": 69,
    "seventy one": 71,
    "seventy two": 72,
    "seventy three": 73,
    "seventy four": 74,
    "seventy five": 75,
    "seventy six": 76,
    "seventy seven": 77,
    "seventy eight": 78,
    "seventy nine": 79,
    "eighty one": 81,
    "eighty two": 82,
    "eighty three": 83,
    "eighty four": 84,
    "eighty five": 85,
    "eighty six": 86,
    "eighty seven": 87,
    "eighty eight": 88,
    "eighty nine": 89,
    "ninety one": 91,
    "ninety two": 92,
    "ninety three": 93,
    "ninety four": 94,
    "ninety five": 95,
    "ninety six": 96,
    "ninety seven": 97,
    "ninety eight": 98,
    "ninety nine": 99,
}


def normalize_devanagari(text: str) -> str:
    """Convert Devanagari digits to ASCII."""
    return "".join(DEVANAGARI_DIGITS.get(c, c) for c in text)


def extract_digits(text: str) -> list[float]:
    """Extract numeric digits from text."""
    pattern = r"\b\d+(?:\.\d+)?\b"
    matches = re.findall(pattern, text)
    return [float(m) for m in matches]


def extract_english_numbers(text: str) -> list[float]:
    """Extract English number words from text."""
    text_lower = text.lower()
    found = []

    # Check compounds first (longer phrases)
    for word, value in ENGLISH_COMPOUNDS.items():
        if re.search(r"\b" + re.escape(word) + r"\b", text_lower):
            found.append(value)
            return found

    # Then check basic numbers
    for word, value in ENGLISH_NUMBERS.items():
        if re.search(r"\b" + re.escape(word) + r"\b", text_lower):
            found.append(value)
            return found

    return found


def extract_hindi_numbers(text: str) -> list[float]:
    """Extract Hindi number words (transliterated) from text."""
    text_lower = text.lower()
    found = []
    # Combine variations and standard, sort by length (longest first)
    all_hindi = {**HINDI_VARIATIONS, **HINDI_NUMBERS}
    sorted_keys = sorted(all_hindi.keys(), key=len, reverse=True)
    for word in sorted_keys:
        canonical = HINDI_VARIATIONS.get(word, word)
        if canonical in HINDI_NUMBERS and re.search(
            r"\b" + re.escape(word) + r"\b", text_lower
        ):
            found.append(HINDI_NUMBERS[canonical])
            return found
    return found


def extract_devanagari_numbers(text: str) -> list[float]:
    """Extract Devanagari number words from text."""
    found = []
    # Sort by length (longest first)
    sorted_keys = sorted(DEVANAGARI_NUMBERS.keys(), key=len, reverse=True)
    for word in sorted_keys:
        if re.search(r"\b" + re.escape(word) + r"\b", text):
            found.append(DEVANAGARI_NUMBERS[word])
            return found
    return found


def normalize_number(text: str) -> float | None:
    """
    Extract the first recognized number from text.

    Priority: digits > English words > Hindi words > Devanagari words
    Returns None if no number found.
    """
    # Normalize Devanagari digits first
    text = normalize_devanagari(text)

    # Try digits
    digits = extract_digits(text)
    if digits:
        return digits[0]

    # Try English words
    english = extract_english_numbers(text)
    if english:
        return english[0]

    # Try Hindi words
    hindi = extract_hindi_numbers(text)
    if hindi:
        return hindi[0]

    # Try Devanagari words
    devanagari = extract_devanagari_numbers(text)
    if devanagari:
        return devanagari[0]

    return None


def extract_all_numbers(text: str) -> list[float]:
    """Extract all numbers from text in order of appearance."""
    text = normalize_devanagari(text)
    numbers = []

    # Find all digit matches with positions
    for match in re.finditer(r"\b\d+(?:\.\d+)?\b", text):
        numbers.append((match.start(), float(match.group())))

    # Find English word numbers
    text_lower = text.lower()
    # Check compounds first
    for word, value in ENGLISH_COMPOUNDS.items():
        for match in re.finditer(r"\b" + re.escape(word) + r"\b", text_lower):
            numbers.append((match.start(), value))
    # Then basic
    for word, value in ENGLISH_NUMBERS.items():
        for match in re.finditer(r"\b" + re.escape(word) + r"\b", text_lower):
            numbers.append((match.start(), value))

    # Find Hindi word numbers
    all_hindi = {**HINDI_VARIATIONS, **HINDI_NUMBERS}
    sorted_keys = sorted(all_hindi.keys(), key=len, reverse=True)
    for word in sorted_keys:
        canonical = HINDI_VARIATIONS.get(word, word)
        if canonical in HINDI_NUMBERS:
            for match in re.finditer(r"\b" + re.escape(word) + r"\b", text_lower):
                numbers.append((match.start(), HINDI_NUMBERS[canonical]))

    # Find Devanagari word numbers
    sorted_devanagari = sorted(DEVANAGARI_NUMBERS.keys(), key=len, reverse=True)
    for word in sorted_devanagari:
        for match in re.finditer(r"\b" + re.escape(word) + r"\b", text):
            numbers.append((match.start(), DEVANAGARI_NUMBERS[word]))

    # Sort by position and return values
    numbers.sort(key=lambda x: x[0])
    return [n[1] for n in numbers]


def is_valid_quantity(q: float | None) -> bool:
    """Check if quantity is valid (positive number)."""
    return q is not None and q > 0
