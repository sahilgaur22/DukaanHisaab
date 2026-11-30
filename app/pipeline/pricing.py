"""Deterministic pricing, unit conversion, and order/udhaar totals."""

from __future__ import annotations

from dataclasses import dataclass

from app.models import OrderItem, PriceItem
from app.pipeline.translit import canonical_unit

# Conversion factors from requested unit -> catalog base unit
_UNIT_CONVERSIONS: dict[tuple[str, str], float] = {
    ("gram", "kg"): 0.001,
    ("kg", "gram"): 1000.0,
    ("ml", "litre"): 0.001,
    ("litre", "ml"): 1000.0,
    ("piece", "dozen"): 1.0 / 12.0,
    ("dozen", "piece"): 12.0,
}


def convert_quantity(quantity: float, from_unit: str | None, to_unit: str) -> tuple[float, str]:
    """Convert `quantity` from `from_unit` into `to_unit` when compatible."""
    src = canonical_unit(from_unit)
    dst = canonical_unit(to_unit)
    if src in {"unit", dst}:
        return quantity, dst
    factor = _UNIT_CONVERSIONS.get((src, dst))
    if factor is not None:
        return round(quantity * factor, 4), dst
    return quantity, src


def price_order_item(
    *,
    matched_item: PriceItem | None,
    raw_name: str,
    quantity: float,
    unit: str | None,
    confidence: float,
) -> OrderItem:
    """Compute a single OrderItem deterministically from catalog unit price."""
    if matched_item is None:
        return OrderItem(
            item_id=None,
            name=raw_name,
            raw_name=raw_name,
            quantity=quantity,
            unit=canonical_unit(unit),
            unit_price=0.0,
            line_total=0.0,
            confidence=confidence,
            matched=False,
        )

    effective_qty, effective_unit = convert_quantity(quantity, unit, matched_item.unit)
    # If incompatible explicit unit was requested, keep requested unit but bill per catalog unit only when same
    if effective_unit == canonical_unit(matched_item.unit):
        line_total = round(effective_qty * matched_item.price_per_unit, 2)
        display_qty = effective_qty
        display_unit = matched_item.unit
    else:
        line_total = round(quantity * matched_item.price_per_unit, 2)
        display_qty = quantity
        display_unit = effective_unit

    return OrderItem(
        item_id=matched_item.id,
        name=matched_item.name,
        raw_name=raw_name,
        quantity=display_qty,
        unit=display_unit,
        unit_price=matched_item.price_per_unit,
        line_total=line_total,
        confidence=confidence,
        matched=True,
    )


@dataclass(frozen=True)
class TotalsBreakdown:
    subtotal: float
    payment_received: float
    udhaar_added: float


def compute_totals(
    *,
    items: list[OrderItem],
    payment_amount: float = 0.0,
    explicit_udhaar_amount: float = 0.0,
    is_udhaar: bool = False,
) -> TotalsBreakdown:
    """Compute deterministic subtotal, payment received, and udhaar added."""
    items_subtotal = round(sum(item.line_total for item in items), 2)
    payment = max(0.0, round(payment_amount, 2))
    explicit_udhaar = max(0.0, round(explicit_udhaar_amount, 2))

    # Amount-only udhaar/payment note (e.g. "Ramesh ne 200 diye aur 300 ka saman udhaar")
    if items_subtotal == 0.0 and explicit_udhaar > 0.0:
        return TotalsBreakdown(
            subtotal=explicit_udhaar,
            payment_received=payment,
            udhaar_added=explicit_udhaar,
        )

    # Pure payment (no items, no new udhaar)
    if items_subtotal == 0.0 and payment > 0.0:
        return TotalsBreakdown(
            subtotal=0.0,
            payment_received=payment,
            udhaar_added=0.0,
        )

    # Itemized order
    if is_udhaar:
        udhaar_added = max(0.0, round(items_subtotal - payment, 2))
        return TotalsBreakdown(
            subtotal=items_subtotal,
            payment_received=payment,
            udhaar_added=udhaar_added,
        )

    # Cash order (not marked udhaar): if no partial payment given, full subtotal is paid
    paid = payment if payment > 0.0 else items_subtotal
    udhaar_added = max(0.0, round(items_subtotal - paid, 2))
    return TotalsBreakdown(
        subtotal=items_subtotal,
        payment_received=paid,
        udhaar_added=udhaar_added,
    )
