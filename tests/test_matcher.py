"""Tests for fuzzy customer and item matching with typos, scripts, and ambiguity."""

import json
from pathlib import Path

from app.models import Customer, PriceItem
from app.pipeline.matcher import match_customer, match_item

SEED_DIR = Path(__file__).resolve().parent.parent / "seed"


def _load_seed() -> tuple[list[Customer], list[PriceItem]]:
    customers = [Customer(**r) for r in json.loads((SEED_DIR / "customers.json").read_text(encoding="utf-8"))]
    items = [PriceItem(**r) for r in json.loads((SEED_DIR / "price_list.json").read_text(encoding="utf-8"))]
    return customers, items


def test_customer_exact_typo_and_devanagari_matching() -> None:
    customers, _ = _load_seed()

    ramesh = match_customer("Ramesh", customers)
    assert ramesh.matched is not None
    assert ramesh.matched.id == "cust_ramesh"
    assert ramesh.level == "high"

    ramesh_hi = match_customer("रमेश", customers)
    assert ramesh_hi.matched is not None
    assert ramesh_hi.matched.id == "cust_ramesh"

    suresh = match_customer("Suresh Sarma", customers)
    assert suresh.matched is not None
    assert suresh.matched.id == "cust_suresh_sharma"


def test_ambiguous_sharma_ji_returns_both_candidates() -> None:
    customers, _ = _load_seed()

    res = match_customer("Sarma ji", customers)
    assert res.matched is None
    assert res.ambiguous is True
    names = {c.name for c in res.candidates}
    assert names == {"Suresh Sharma", "Mahesh Sharma"}


def test_unknown_customer_returns_low_confidence() -> None:
    customers, _ = _load_seed()

    res = match_customer("Zubin Mehta", customers)
    assert res.matched is None
    assert res.level == "low"


def test_item_matching_typos_and_devanagari() -> None:
    _, items = _load_seed()

    aata = match_item("ata", items)
    assert aata.matched is not None
    assert aata.matched.id == "item_aata"
    assert aata.level == "high"

    tel = match_item("tel", items)
    assert tel.matched is not None
    assert tel.matched.id == "item_sarson_tel"

    cheeni = match_item("चीनी", items)
    assert cheeni.matched is not None
    assert cheeni.matched.id == "item_cheeni"

    maggi = match_item("maigee", items)
    assert maggi.matched is not None
    assert maggi.matched.id == "item_maggi"

    biskut = match_item("biskut", items)
    assert biskut.matched is not None
    assert biskut.matched.id == "item_biscuit"
