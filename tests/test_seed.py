"""Tests verifying seed data integrity and counts."""

import json
from datetime import date
from pathlib import Path

from app.store import JsonStore

SEED_DIR = Path(__file__).resolve().parent.parent / "seed"


def test_seed_counts_and_sharmas() -> None:
    price_list = json.loads((SEED_DIR / "price_list.json").read_text(encoding="utf-8"))
    customers = json.loads((SEED_DIR / "customers.json").read_text(encoding="utf-8"))
    ledger = json.loads((SEED_DIR / "ledger.json").read_text(encoding="utf-8"))
    samples = json.loads((SEED_DIR / "samples.json").read_text(encoding="utf-8"))

    assert len(price_list) == 25
    assert len(customers) == 8
    assert len(samples) == 4
    assert len(ledger) >= 12

    sharmas = [c for c in customers if "sharma" in c["name"].lower()]
    assert len(sharmas) == 2


def test_seed_one_customer_38_days_overdue() -> None:
    customers = json.loads((SEED_DIR / "customers.json").read_text(encoding="utf-8"))
    ref_day = date(2026, 11, 30)
    overdue_38 = [
        c
        for c in customers
        if c["balance"] > 0 and (ref_day - date.fromisoformat(c["due_date"])).days == 38
    ]
    assert len(overdue_38) == 1
    assert overdue_38[0]["name"] == "Anil Yadav"


def test_seed_ledger_balances_reconcile(tmp_path: Path) -> None:
    store = JsonStore(data_dir=tmp_path / "data", seed_dir=SEED_DIR)
    store.ensure_initialized()

    customers = store.read("customers")
    ledger = store.read("ledger")

    computed: dict[str, float] = {c["id"]: 0.0 for c in customers}
    for entry in ledger:
        if entry["entry_type"] == "udhaar":
            computed[entry["customer_id"]] += entry["amount"]
        elif entry["entry_type"] == "payment":
            computed[entry["customer_id"]] -= entry["amount"]

    for cust in customers:
        assert computed[cust["id"]] == cust["balance"], f"Mismatch for {cust['name']}"
