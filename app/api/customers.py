"""API routes for customers, price list, and sample notes."""

from __future__ import annotations

import re
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.models import Customer, CustomerCreate, CustomerUpdate, PriceItem
from app.store import get_store

router = APIRouter(prefix="/api", tags=["customers", "price-list"])


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return slug or "customer"


@router.get("/customers", response_model=list[Customer])
def list_customers(q: str | None = Query(default=None)) -> list[Customer]:
    rows = get_store().read("customers")
    customers = [Customer(**row) for row in rows]
    if not q:
        return customers
    needle = q.strip().lower()
    return [
        c
        for c in customers
        if needle in c.name.lower()
        or needle in c.name_hi.lower()
        or needle in c.locality.lower()
        or any(needle in alias.lower() for alias in c.aliases)
    ]


@router.get("/customers/{customer_id}")
def get_customer_detail(customer_id: str) -> dict[str, Any]:
    store = get_store()
    customers = store.read("customers")
    match = next((c for c in customers if c["id"] == customer_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    ledger = [e for e in store.read("ledger") if e["customer_id"] == customer_id]
    return {"customer": Customer(**match).model_dump(), "ledger": ledger}


@router.post("/customers", response_model=Customer, status_code=201)
def create_customer(payload: CustomerCreate) -> Customer:
    aliases = list(dict.fromkeys([payload.name.lower(), *payload.aliases]))
    new_cust = Customer(
        id=f"cust_{_slugify(payload.name)}_{uuid.uuid4().hex[:4]}",
        name=payload.name.strip(),
        name_hi=payload.name_hi.strip(),
        aliases=aliases,
        phone=payload.phone.strip(),
        locality=payload.locality.strip(),
        credit_limit=payload.credit_limit,
        due_days=payload.due_days,
        reminder_mode=payload.reminder_mode,
    )

    def _append(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [*rows, new_cust.model_dump()]

    get_store().update("customers", _append)
    return new_cust


@router.patch("/customers/{customer_id}", response_model=Customer)
def update_customer(customer_id: str, payload: CustomerUpdate) -> Customer:
    updates = payload.model_dump(exclude_unset=True)
    updated_holder: list[Customer] = []

    def _mutate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for row in rows:
            if row["id"] == customer_id:
                merged = {**row, **updates}
                cust = Customer(**merged)
                updated_holder.append(cust)
                out.append(cust.model_dump())
            else:
                out.append(row)
        return out

    get_store().update("customers", _mutate)
    if not updated_holder:
        raise HTTPException(status_code=404, detail="Customer not found")
    return updated_holder[0]


@router.get("/price-list", response_model=list[PriceItem])
def list_price_items(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
) -> list[PriceItem]:
    rows = get_store().read("price_list")
    items = [PriceItem(**row) for row in rows]
    if category:
        cat = category.strip().lower()
        items = [i for i in items if i.category.lower() == cat]
    if q:
        needle = q.strip().lower()
        items = [
            i
            for i in items
            if needle in i.name.lower()
            or needle in i.name_hi.lower()
            or any(needle in alias.lower() for alias in i.aliases)
        ]
    return items


@router.get("/samples")
def list_samples() -> list[dict[str, Any]]:
    return get_store().read("samples")
