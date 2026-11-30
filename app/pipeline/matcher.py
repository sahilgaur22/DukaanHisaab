"""Fuzzy customer and item matcher with confidence levels and ambiguity detection."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Literal

from app.models import Customer, PriceItem
from app.pipeline.translit import devanagari_to_roman

ConfidenceLevel = Literal["high", "medium", "low"]

HIGH_CONFIDENCE = 0.85
MEDIUM_CONFIDENCE = 0.65


def _clean(text: str) -> str:
    roman = devanagari_to_roman(text).lower()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", roman)
    return re.sub(r"\s+", " ", cleaned).strip()


def _phonetic(text: str) -> str:
    """Fold common Hinglish vowel/consonant spelling variants."""
    s = _clean(text)
    s = s.replace("sh", "s").replace("ph", "f").replace("v", "w").replace("z", "j")
    s = s.replace("ee", "i").replace("oo", "u").replace("aa", "a")
    s = re.sub(r"(.)\1+", r"\1", s)
    return s


def _similarity(query: str, candidate: str) -> float:
    q = _clean(query)
    c = _clean(candidate)
    if not q or not c:
        return 0.0
    if q == c:
        return 1.0

    pq = _phonetic(q)
    pc = _phonetic(c)
    if pq == pc:
        return 0.96

    raw_ratio = SequenceMatcher(None, q, c).ratio()
    phonetic_ratio = SequenceMatcher(None, pq, pc).ratio()

    q_tokens = set(q.split())
    c_tokens = set(c.split())
    token_bonus = 0.0
    if q_tokens and c_tokens:
        overlap = len(q_tokens & c_tokens) / max(len(q_tokens), len(c_tokens))
        token_bonus = overlap * 0.12

    return min(0.99, max(raw_ratio, phonetic_ratio) + token_bonus * (1.0 - max(raw_ratio, phonetic_ratio)))


def confidence_level(score: float) -> ConfidenceLevel:
    if score >= HIGH_CONFIDENCE:
        return "high"
    if score >= MEDIUM_CONFIDENCE:
        return "medium"
    return "low"


@dataclass
class CustomerMatch:
    matched: Customer | None
    confidence: float
    level: ConfidenceLevel
    ambiguous: bool = False
    candidates: list[Customer] = field(default_factory=list)


@dataclass
class ItemMatch:
    matched: PriceItem | None
    confidence: float
    level: ConfidenceLevel
    ambiguous: bool = False
    candidates: list[PriceItem] = field(default_factory=list)


def match_customer(query: str | None, customers: list[Customer]) -> CustomerMatch:
    """Match a spoken/typed customer query against known customers."""
    if not query or not _clean(query):
        return CustomerMatch(matched=None, confidence=0.0, level="low")

    scored: list[tuple[float, Customer]] = []
    for cust in customers:
        variants = [cust.name, cust.name_hi, *cust.aliases]
        best = max((_similarity(query, v) for v in variants if v), default=0.0)
        scored.append((best, cust))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored or scored[0][0] < MEDIUM_CONFIDENCE:
        return CustomerMatch(
            matched=None,
            confidence=round(scored[0][0], 3) if scored else 0.0,
            level="low",
            candidates=[c for s, c in scored[:3] if s >= 0.45],
        )

    top_score, top_cust = scored[0]
    close_peers = [c for s, c in scored if top_score - s <= 0.08 and s >= MEDIUM_CONFIDENCE]

    if len(close_peers) > 1:
        return CustomerMatch(
            matched=None,
            confidence=round(top_score, 3),
            level=confidence_level(top_score),
            ambiguous=True,
            candidates=close_peers[:4],
        )

    return CustomerMatch(
        matched=top_cust,
        confidence=round(top_score, 3),
        level=confidence_level(top_score),
        ambiguous=False,
        candidates=[top_cust],
    )


def match_item(query: str | None, price_list: list[PriceItem]) -> ItemMatch:
    """Match a spoken/typed item query against the store price list."""
    if not query or not _clean(query):
        return ItemMatch(matched=None, confidence=0.0, level="low")

    scored: list[tuple[float, PriceItem]] = []
    for item in price_list:
        variants = [item.name, item.name_hi, *item.aliases]
        best = max((_similarity(query, v) for v in variants if v), default=0.0)
        scored.append((best, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored or scored[0][0] < MEDIUM_CONFIDENCE:
        return ItemMatch(
            matched=None,
            confidence=round(scored[0][0], 3) if scored else 0.0,
            level="low",
            candidates=[i for s, i in scored[:3] if s >= 0.45],
        )

    top_score, top_item = scored[0]
    # Exact match (1.0) wins even if another item shares a generic substring
    if top_score < 0.99:
        close_peers = [i for s, i in scored if top_score - s <= 0.04 and s >= MEDIUM_CONFIDENCE]
        if len(close_peers) > 1:
            return ItemMatch(
                matched=None,
                confidence=round(top_score, 3),
                level=confidence_level(top_score),
                ambiguous=True,
                candidates=close_peers[:4],
            )

    return ItemMatch(
        matched=top_item,
        confidence=round(top_score, 3),
        level=confidence_level(top_score),
        ambiguous=False,
        candidates=[top_item],
    )
