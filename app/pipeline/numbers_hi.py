"""Hindi and English number-word parser and in-place text normaliser."""

from __future__ import annotations

import re

from app.pipeline.translit import devanagari_to_roman, normalize_units

CARDINAL_WORDS: dict[str, float] = {
    "zero": 0,
    "shunya": 0,
    "ek": 1,
    "ik": 1,
    "one": 1,
    "do": 2,
    "two": 2,
    "teen": 3,
    "tin": 3,
    "three": 3,
    "chaar": 4,
    "char": 4,
    "four": 4,
    "paanch": 5,
    "panch": 5,
    "five": 5,
    "chhe": 6,
    "che": 6,
    "chhah": 6,
    "six": 6,
    "saat": 7,
    "sat": 7,
    "seven": 7,
    "aath": 8,
    "ath": 8,
    "eight": 8,
    "nau": 9,
    "nine": 9,
    "das": 10,
    "ten": 10,
    "gyarah": 11,
    "gyara": 11,
    "eleven": 11,
    "barah": 12,
    "bara": 12,
    "twelve": 12,
    "terah": 13,
    "tera": 13,
    "thirteen": 13,
    "chaudah": 14,
    "chauda": 14,
    "fourteen": 14,
    "pandrah": 15,
    "pandra": 15,
    "fifteen": 15,
    "solah": 16,
    "sola": 16,
    "sixteen": 16,
    "satrah": 17,
    "satra": 17,
    "seventeen": 17,
    "atharah": 18,
    "athara": 18,
    "eighteen": 18,
    "unnis": 19,
    "unees": 19,
    "nineteen": 19,
    "bees": 20,
    "bis": 20,
    "twenty": 20,
    "ikkees": 21,
    "ikkis": 21,
    "baees": 22,
    "bais": 22,
    "tees": 30,
    "tis": 30,
    "thirty": 30,
    "teyees": 23,
    "chaubees": 24,
    "chaubis": 24,
    "pachees": 25,
    "pachis": 25,
    "pachhis": 25,
    "pachchees": 25,
    "chhabbees": 26,
    "chhabbis": 26,
    "sattaees": 27,
    "atthaees": 28,
    "untees": 29,
    "chalis": 40,
    "chaalis": 40,
    "forty": 40,
    "pachas": 50,
    "pachaas": 50,
    "fifty": 50,
    "saath": 60,
    "sath": 60,
    "sixty": 60,
    "sattar": 70,
    "seventy": 70,
    "assi": 80,
    "assee": 80,
    "eighty": 80,
    "nabbe": 90,
    "ninety": 90,
}

SCALE_WORDS: dict[str, int] = {
    "sau": 100,
    "sow": 100,
    "hundred": 100,
    "hazar": 1000,
    "hazaar": 1000,
    "thousand": 1000,
}

FRACTION_BASES: dict[str, float] = {
    "aadha": 0.5,
    "adha": 0.5,
    "half": 0.5,
    "pao": 0.25,
    "paav": 0.25,
    "quarter": 0.25,
    "pauna": 0.75,
    "dedh": 1.5,
    "derh": 1.5,
    "dhai": 2.5,
    "adhaai": 2.5,
}

FRACTION_PREFIXES = {"sawa", "sava", "sadhe", "saadhe", "sade", "paune", "paun"}

_VERB_BEFORE_DO = {"bhej", "de", "kar", "likh", "rakh", "bata", "daal", "laga", "pakad"}

_TOKEN_RE = re.compile(r"[a-zA-Z0-9]+(?:\.[0-9]+)?|[^\w\s]|\s+")


def _is_numeric_token(tok: str) -> bool:
    return bool(re.fullmatch(r"\d+(?:\.\d+)?", tok))


def _token_value(tok: str) -> float | None:
    low = tok.lower()
    if _is_numeric_token(low):
        return float(low)
    return CARDINAL_WORDS.get(low)


def _format_num(val: float) -> str:
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    return f"{val:.2f}".rstrip("0").rstrip(".")


def _parse_number_span(words: list[str], start: int) -> tuple[float | None, int]:
    """Parse a Hindi/English number expression starting at `start`.

    Returns (value, next_index). Returns (None, start) if no number starts here.
    """
    n = len(words)
    if start >= n:
        return None, start

    first = words[start].lower()

    # Handle prefix modifiers: sawa / sadhe / paune
    if first in FRACTION_PREFIXES:
        idx = start + 1
        if idx < n and words[idx].lower() in SCALE_WORDS:
            scale = SCALE_WORDS[words[idx].lower()]
            if first in {"sawa", "sava"}:
                return 1.25 * scale, idx + 1
            if first in {"paune", "paun"}:
                return 0.75 * scale, idx + 1
            if first in {"sadhe", "saadhe", "sade"}:
                return 1.5 * scale, idx + 1

        if idx < n:
            next_val = _token_value(words[idx])
            if next_val is not None:
                if first in {"sawa", "sava"}:
                    base = next_val + 0.25
                elif first in {"sadhe", "saadhe", "sade"}:
                    base = next_val + 0.5
                else:  # paune
                    base = next_val - 0.25
                idx += 1
                if idx < n and words[idx].lower() in SCALE_WORDS:
                    scale = SCALE_WORDS[words[idx].lower()]
                    total = base * scale
                    idx += 1
                    # Optional trailing tens/ones e.g. "sawa do sau pachas"
                    if idx < n and _token_value(words[idx]) is not None:
                        tail, idx = _parse_number_span(words, idx)
                        if tail is not None and tail < scale:
                            total += tail
                    return total, idx
                return base, idx

        if first in {"sawa", "sava"}:
            return 1.25, start + 1
        return None, start

    # Handle dedh / dhai / aadha / pao
    if first in FRACTION_BASES:
        base = FRACTION_BASES[first]
        idx = start + 1
        if idx < n and words[idx].lower() in SCALE_WORDS:
            scale = SCALE_WORDS[words[idx].lower()]
            return base * scale, idx + 1
        return base, idx

    # Handle standalone scale word like "sau rupaye" -> 100
    if first in SCALE_WORDS:
        scale = SCALE_WORDS[first]
        idx = start + 1
        total = float(scale)
        if idx < n and _token_value(words[idx]) is not None:
            tail, idx = _parse_number_span(words, idx)
            if tail is not None and tail < scale:
                total += tail
        return total, idx

    # Handle cardinal / digit followed optionally by scale words (e.g., "do sau pachees", "2 hazar")
    val = _token_value(words[start])
    if val is None:
        return None, start

    idx = start + 1
    if idx < n and words[idx].lower() in SCALE_WORDS:
        total = 0.0
        cur = val
        while idx < n and words[idx].lower() in SCALE_WORDS:
            scale = SCALE_WORDS[words[idx].lower()]
            total += cur * scale
            idx += 1
            if idx < n and _token_value(words[idx]) is not None:
                next_val = _token_value(words[idx])
                assert next_val is not None
                if idx + 1 < n and words[idx + 1].lower() in SCALE_WORDS:
                    cur = next_val
                    idx += 1
                else:
                    tail, idx = _parse_number_span(words, idx)
                    if tail is not None:
                        total += tail
                    cur = 0.0
                    break
            else:
                cur = 0.0
        return total + cur, idx

    # Don't rewrite plain ASCII digits unless combined with scale words
    if _is_numeric_token(words[start]):
        return None, start

    return val, idx


def normalize_hindi_numbers(text: str) -> str:
    """Replace Hindi/English number-word expressions in Roman text with digits."""
    parts = _TOKEN_RE.findall(text)
    word_positions = [
        i for i, p in enumerate(parts) if p.strip() and re.fullmatch(r"[a-zA-Z0-9]+(?:\.[0-9]+)?", p)
    ]
    words = [parts[i] for i in word_positions]

    replacements: dict[int, tuple[int, str]] = {}
    wi = 0
    while wi < len(words):
        cur_low = words[wi].lower()
        # Skip Hindi verb "do" ("bhej do", "de do", "kar do") and English "one" after determiner
        if cur_low == "do" and wi > 0 and words[wi - 1].lower() in _VERB_BEFORE_DO:
            wi += 1
            continue
        if cur_low == "one" and wi > 0 and words[wi - 1].lower() in {"this", "that"}:
            wi += 1
            continue
        val, next_wi = _parse_number_span(words, wi)
        if val is not None and next_wi > wi:
            replacements[wi] = (next_wi, _format_num(val))
            wi = next_wi
        else:
            wi += 1

    if not replacements:
        return text

    out: list[str] = []
    pos_to_widx = {part_idx: w_idx for w_idx, part_idx in enumerate(word_positions)}
    pi = 0
    while pi < len(parts):
        w_idx = pos_to_widx.get(pi)
        if w_idx is not None and w_idx in replacements:
            end_w_idx, formatted = replacements[w_idx]
            out.append(formatted)
            last_part_idx = word_positions[end_w_idx - 1]
            pi = last_part_idx + 1
        else:
            out.append(parts[pi])
            pi += 1
    return "".join(out)


def normalize_text(text: str) -> str:
    """Normalise Devanagari script/digits, Hindi number words, and units."""
    roman = devanagari_to_roman(text)
    numbered = normalize_hindi_numbers(roman)
    unit_norm = normalize_units(numbered)
    return re.sub(r"\s+", " ", unit_norm).strip()
