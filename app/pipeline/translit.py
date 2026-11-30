"""Script and unit normalisation for Roman Hinglish, Devanagari, and English."""

from __future__ import annotations

import re

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_VOWELS = {
    "अ": "a",
    "आ": "aa",
    "इ": "i",
    "ई": "ee",
    "उ": "u",
    "ऊ": "oo",
    "ऋ": "ri",
    "ए": "e",
    "ऐ": "ai",
    "ओ": "o",
    "औ": "au",
}

_MATRAS = {
    "ा": "a",
    "ि": "i",
    "ी": "ee",
    "ु": "u",
    "ू": "oo",
    "ृ": "ri",
    "े": "e",
    "ै": "ai",
    "ो": "o",
    "ौ": "au",
}

_CONSONANTS = {
    "क": "k",
    "ख": "kh",
    "ग": "g",
    "घ": "gh",
    "ङ": "n",
    "च": "ch",
    "छ": "chh",
    "ज": "j",
    "झ": "jh",
    "ञ": "n",
    "ट": "t",
    "ठ": "th",
    "ड": "d",
    "ढ": "dh",
    "ण": "n",
    "त": "t",
    "थ": "th",
    "द": "d",
    "ध": "dh",
    "न": "n",
    "प": "p",
    "फ": "ph",
    "ब": "b",
    "भ": "bh",
    "म": "m",
    "य": "y",
    "र": "r",
    "ल": "l",
    "व": "w",
    "श": "sh",
    "ष": "sh",
    "स": "s",
    "ह": "h",
}

_NUKTA_OVERRIDES = {
    "क़": "q",
    "ख़": "kh",
    "ग़": "gh",
    "ज़": "z",
    "ड़": "r",
    "ढ़": "dh",
    "फ़": "f",
}

_HALANT = "्"
_NUKTA = "़"
_NASALS = {"ं": "n", "ँ": "n", "ः": "h"}

UNIT_ALIASES: dict[str, str] = {
    "kilo": "kg",
    "kilos": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "kg": "kg",
    "kgs": "kg",
    "g": "gram",
    "gm": "gram",
    "gms": "gram",
    "gram": "gram",
    "grams": "gram",
    "graam": "gram",
    "liter": "litre",
    "liters": "litre",
    "litre": "litre",
    "litres": "litre",
    "leetar": "litre",
    "ltr": "litre",
    "ltrs": "litre",
    "l": "litre",
    "ml": "ml",
    "millilitre": "ml",
    "milliliter": "ml",
    "pkt": "packet",
    "pkts": "packet",
    "pack": "packet",
    "packs": "packet",
    "packet": "packet",
    "packets": "packet",
    "paiket": "packet",
    "pouch": "packet",
    "paauch": "packet",
    "pc": "piece",
    "pcs": "piece",
    "piece": "piece",
    "pieces": "piece",
    "pees": "piece",
    "nag": "piece",
    "darjan": "dozen",
    "darajan": "dozen",
    "doz": "dozen",
    "dozen": "dozen",
    "botal": "bottle",
    "bottle": "bottle",
    "bottles": "bottle",
}

_DEVANAGARI_WORD_RE = re.compile(r"[\u0900-\u097F]+")
_UNIT_PATTERN = re.compile(
    r"\b(" + "|".join(sorted(UNIT_ALIASES.keys(), key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


def normalize_digits(text: str) -> str:
    """Convert Devanagari digits (०-९) to ASCII digits (0-9)."""
    return text.translate(DEVANAGARI_DIGITS)


def _transliterate_devanagari_word(word: str) -> str:
    out: list[str] = []
    i = 0
    n = len(word)
    while i < n:
        ch = word[i]
        if ch in _VOWELS:
            out.append(_VOWELS[ch])
            i += 1
            continue
        if ch in _NASALS:
            out.append(_NASALS[ch])
            i += 1
            continue
        if ch in _CONSONANTS:
            if i + 1 < n and word[i + 1] == _NUKTA:
                base = _NUKTA_OVERRIDES.get(ch + _NUKTA, _CONSONANTS[ch])
                i += 2
            else:
                base = _CONSONANTS[ch]
                i += 1

            if i < n and word[i] == _HALANT:
                out.append(base)
                i += 1
                continue
            if i < n and word[i] in _MATRAS:
                out.append(base + _MATRAS[word[i]])
                i += 1
                continue

            # Drop trailing schwa at end of word, keep inherent 'a' mid-word
            is_word_end = i >= n or (i == n - 1 and word[i] in _NASALS)
            out.append(base if is_word_end else base + "a")
            continue
        if ch in _MATRAS:
            out.append(_MATRAS[ch])
        elif ch == "।":
            out.append(".")
        i += 1
    return "".join(out)


def devanagari_to_roman(text: str) -> str:
    """Transliterate Devanagari spans and digits into clean ASCII Roman text."""
    converted = normalize_digits(text).replace("।", ".").replace("॥", ".")
    return _DEVANAGARI_WORD_RE.sub(
        lambda m: _transliterate_devanagari_word(m.group(0)), converted
    )


def canonical_unit(unit: str | None) -> str:
    """Map any Hindi/English unit alias to its canonical unit name."""
    if not unit:
        return "unit"
    cleaned = devanagari_to_roman(unit).strip().lower()
    return UNIT_ALIASES.get(cleaned, cleaned or "unit")


def normalize_units(text: str) -> str:
    """Replace unit aliases in text with canonical unit words."""
    def _replace(match: re.Match[str]) -> str:
        token = match.group(1)
        # Preserve single-letter 'l' only when preceded by a digit (e.g. "2 l tel")
        if token.lower() == "l":
            start = match.start()
            prefix = text[:start].rstrip()
            if not prefix or not prefix[-1].isdigit():
                return token
        return UNIT_ALIASES.get(token.lower(), token.lower())

    return _UNIT_PATTERN.sub(_replace, text)
