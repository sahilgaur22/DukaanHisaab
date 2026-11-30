"""Tests for deterministic pricing, unit conversions, and totals calculation."""

from app.models import PriceItem
from app.pipeline.pricing import compute_totals, price_order_item


def test_item_pricing_and_unit_conversions() -> None:
    aata = PriceItem(id="item_aata", name="Chakki Aata", unit="kg", price_per_unit=42)
    tel = PriceItem(id="item_sarson_tel", name="Sarson Tel", unit="litre", price_per_unit=165)
    anda = PriceItem(id="item_anda", name="Anda", unit="dozen", price_per_unit=84)

    line_aata = price_order_item(
        matched_item=aata, raw_name="aata", quantity=2, unit="kg", confidence=1.0
    )
    assert line_aata.line_total == 84.0

    line_half_kg = price_order_item(
        matched_item=aata, raw_name="aata", quantity=500, unit="gram", confidence=0.95
    )
    assert line_half_kg.quantity == 0.5
    assert line_half_kg.unit == "kg"
    assert line_half_kg.line_total == 21.0

    line_half_litre = price_order_item(
        matched_item=tel, raw_name="tel", quantity=500, unit="ml", confidence=0.95
    )
    assert line_half_litre.line_total == 82.5

    line_six_eggs = price_order_item(
        matched_item=anda, raw_name="anda", quantity=6, unit="piece", confidence=0.9
    )
    assert line_six_eggs.line_total == 42.0


def test_unmatched_item_stays_zero_total() -> None:
    line = price_order_item(
        matched_item=None, raw_name="unknown", quantity=2, unit="kg", confidence=0.2
    )
    assert line.matched is False
    assert line.line_total == 0.0


def test_compute_totals_scenarios() -> None:
    aata = PriceItem(id="item_aata", name="Chakki Aata", unit="kg", price_per_unit=42)
    tel = PriceItem(id="item_sarson_tel", name="Sarson Tel", unit="litre", price_per_unit=165)
    items = [
        price_order_item(matched_item=aata, raw_name="aata", quantity=2, unit="kg", confidence=1.0),
        price_order_item(matched_item=tel, raw_name="tel", quantity=1, unit=None, confidence=1.0),
    ]

    # Cash order -> 84 + 165 = 249 paid in full
    cash = compute_totals(items=items, is_udhaar=False)
    assert cash.subtotal == 249.0
    assert cash.payment_received == 249.0
    assert cash.udhaar_added == 0.0

    # Udhaar order with partial payment of 100
    udhaar = compute_totals(items=items, payment_amount=100, is_udhaar=True)
    assert udhaar.subtotal == 249.0
    assert udhaar.payment_received == 100.0
    assert udhaar.udhaar_added == 149.0

    # Mixed sentence without item breakdown: "Ramesh ne 200 diye aur 300 ka saman udhaar"
    mixed = compute_totals(
        items=[], payment_amount=200, explicit_udhaar_amount=300, is_udhaar=True
    )
    assert mixed.subtotal == 300.0
    assert mixed.payment_received == 200.0
    assert mixed.udhaar_added == 300.0

    # Pure payment
    pay_only = compute_totals(items=[], payment_amount=200, is_udhaar=False)
    assert pay_only.subtotal == 0.0
    assert pay_only.payment_received == 200.0
    assert pay_only.udhaar_added == 0.0
