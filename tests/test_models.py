"""Tests for Pydantic models against seed data and validation rules."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.models import (
    Customer,
    ExtractionResult,
    LedgerEntry,
    MessageRequest,
    Notification,
    Order,
    PriceItem,
    Reminder,
)

SEED_DIR = Path(__file__).resolve().parent.parent / "seed"


def test_seed_records_validate_against_models() -> None:
    customers = json.loads((SEED_DIR / "customers.json").read_text(encoding="utf-8"))
    prices = json.loads((SEED_DIR / "price_list.json").read_text(encoding="utf-8"))
    ledger = json.loads((SEED_DIR / "ledger.json").read_text(encoding="utf-8"))

    parsed_customers = [Customer(**row) for row in customers]
    parsed_prices = [PriceItem(**row) for row in prices]
    parsed_ledger = [LedgerEntry(**row) for row in ledger]

    assert len(parsed_customers) == 8
    assert len(parsed_prices) == 25
    assert len(parsed_ledger) == 16


def test_message_request_and_extraction_validation() -> None:
    req = MessageRequest(text="  2 kilo aata  ", channel="customer", input_type="text")
    assert req.text == "2 kilo aata"

    with pytest.raises(ValidationError):
        MessageRequest(text="   ", channel="counter", input_type="voice")

    ext = ExtractionResult(
        intent="order_and_payment",
        customer_name="Ramesh",
        items=[{"item_name": "aata", "quantity": 2, "unit": "kg"}],
        payment_amount=200,
        udhaar_amount=300,
        is_udhaar=True,
    )
    assert ext.payment_amount == 200


def test_order_reminder_and_notification_models() -> None:
    order = Order(
        id="ord_1",
        customer_id="cust_ramesh",
        customer_name="Ramesh Verma",
        subtotal=84,
        source="counter_voice",
        raw_text="2 kilo aata",
    )
    assert order.status == "pending_approval"

    reminder = Reminder(
        id="rem_1",
        customer_id="cust_anil",
        customer_name="Anil Yadav",
        amount=1400,
        days_overdue=38,
        draft_text="Namaste Anil ji, Rs 1400 baaki hai.",
    )
    assert reminder.is_simulated is True

    note = Notification(
        id="not_1",
        customer_id="cust_imran",
        customer_name="Imran Khan",
        kind="due_today",
        message_en="Imran Khan due today",
        message_hi="Imran Khan ki aaj due date hai",
    )
    assert note.read is False
