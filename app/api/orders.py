"""Order approval, rejection, packing status, and ledger update endpoints."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.models import (
    ChannelType,
    Customer,
    InputType,
    LedgerEntry,
    MessageResponse,
    Order,
    OrderItem,
    PriceItem,
    SourceType,
    TraceStep,
    utc_now_iso,
)
from app.pipeline.credit import check_customer_credit
from app.pipeline.llm import LLMClient
from app.pipeline.orchestrator import process_clarification_reply
from app.pipeline.pricing import compute_totals, price_order_item
from app.store import get_store

router = APIRouter(prefix="/api", tags=["orders", "ledger"])


class ApproveOrderItemEdit(BaseModel):
    item_id: str | None = None
    name: str
    quantity: float = Field(gt=0)
    unit: str | None = None


class ApproveOrderRequest(BaseModel):
    customer_id: str | None = None
    items: list[ApproveOrderItemEdit] | None = None
    payment_received: float | None = Field(default=None, ge=0)
    is_udhaar: bool | None = None
    note: str | None = None
    approved_by_voice: bool = False


class PackingUpdateRequest(BaseModel):
    status: Literal["approved", "packing", "done"]


class ClarifyOrderRequest(BaseModel):
    answer: str = Field(min_length=1)
    input_type: Literal["voice", "text"] = "text"


class GuidedItemInput(BaseModel):
    item_id: str = Field(min_length=1)
    quantity: float = Field(gt=0)
    unit: str | None = None


class GuidedEntryRequest(BaseModel):
    customer_id: str | None = None
    items: list[GuidedItemInput] = Field(default_factory=list)
    payment_amount: float = Field(default=0.0, ge=0)
    explicit_udhaar_amount: float = Field(default=0.0, ge=0)
    is_udhaar: bool = False
    channel: ChannelType = "counter"
    input_type: InputType = "text"
    note: str = ""


def _build_confirmation_draft(order: Order, shop_name: str, new_balance: float | None) -> dict[str, str]:
    items_summary = ", ".join(f"{i.quantity:g} {i.unit} {i.name}" for i in order.items) or "Payment/Udhaar"
    bal_en = f" Pending balance: Rs {new_balance:.0f}." if new_balance is not None else ""
    bal_hi = f" Baaki hisaab: Rs {new_balance:.0f}." if new_balance is not None else ""
    return {
        "en": f"[{shop_name}] Order confirmed: {items_summary} (Total Rs {order.subtotal:.0f}, Paid Rs {order.payment_received:.0f}).{bal_en}",
        "hi": f"[{shop_name}] Order pakka hua: {items_summary} (Kul Rs {order.subtotal:.0f}, Jama Rs {order.payment_received:.0f}).{bal_hi}",
    }


@router.get("/orders", response_model=list[Order])
def list_orders(
    status: str | None = Query(default=None),
    source: str | None = Query(default=None),
) -> list[Order]:
    rows = get_store().read("orders")
    orders = [Order(**row) for row in rows]
    if status:
        orders = [o for o in orders if o.status == status]
    if source:
        orders = [o for o in orders if o.source == source]
    return orders


@router.get("/orders/{order_id}", response_model=Order)
def get_order(order_id: str) -> Order:
    rows = get_store().read("orders")
    match = next((row for row in rows if row["id"] == order_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return Order(**match)


@router.post("/orders/{order_id}/approve")
def approve_order(order_id: str, payload: ApproveOrderRequest | None = None) -> dict[str, Any]:
    store = get_store()
    req = payload or ApproveOrderRequest()

    orders_rows = store.read("orders")
    raw_order = next((row for row in orders_rows if row["id"] == order_id), None)
    if raw_order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    order = Order(**raw_order)
    if order.status in {"approved", "packing", "done"}:
        raise HTTPException(status_code=409, detail="Order is already approved")
    if order.status == "rejected":
        raise HTTPException(status_code=409, detail="Rejected order cannot be approved")

    customers_rows = store.read("customers")
    price_rows = store.read("price_list")
    price_map = {p["id"]: PriceItem(**p) for p in price_rows}

    customer_id = req.customer_id or order.customer_id
    customer_dict = next((c for c in customers_rows if c["id"] == customer_id), None) if customer_id else None
    if customer_id and customer_dict is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    # Recompute items and totals deterministically if edited
    updated_items: list[OrderItem] = list(order.items)
    if req.items is not None:
        updated_items = []
        for edit in req.items:
            catalog_item = price_map.get(edit.item_id) if edit.item_id else None
            updated_items.append(
                price_order_item(
                    matched_item=catalog_item,
                    raw_name=edit.name,
                    quantity=edit.quantity,
                    unit=edit.unit,
                    confidence=1.0 if catalog_item else 0.5,
                )
            )

    is_udhaar = req.is_udhaar if req.is_udhaar is not None else order.is_udhaar
    payment_input = req.payment_received if req.payment_received is not None else order.payment_received
    explicit_udhaar = order.udhaar_added if not updated_items else 0.0

    totals = compute_totals(
        items=updated_items,
        payment_amount=payment_input,
        explicit_udhaar_amount=explicit_udhaar,
        is_udhaar=is_udhaar,
    )

    if (totals.udhaar_added > 0 or (not updated_items and totals.payment_received > 0)) and customer_dict is None:
        raise HTTPException(
            status_code=400,
            detail="Please select a customer before approving udhaar or payment",
        )

    now_iso = utc_now_iso()
    order.customer_id = customer_dict["id"] if customer_dict else None
    order.customer_name = customer_dict["name"] if customer_dict else order.customer_name
    order.items = updated_items
    order.subtotal = totals.subtotal
    order.payment_received = totals.payment_received
    order.udhaar_added = totals.udhaar_added
    order.is_udhaar = is_udhaar or totals.udhaar_added > 0
    order.status = "approved"
    order.approved_at = now_iso
    order.trace.append(
        TraceStep(
            step="approve",
            status="ok",
            detail=f"Approved by {'voice' if req.approved_by_voice else 'owner'}; subtotal=Rs {order.subtotal:.0f}, paid=Rs {order.payment_received:.0f}, udhaar=Rs {order.udhaar_added:.0f}",
            timestamp=now_iso,
        )
    )

    # Prepare ledger entries so sum(udhaar) - sum(payment) == customer.balance always holds
    new_ledger_entries: list[dict[str, Any]] = []
    if customer_dict is not None:
        cid = customer_dict["id"]
        cname = customer_dict["name"]
        note_text = req.note or order.raw_text

        if order.is_udhaar or order.udhaar_added > 0:
            udhaar_gross = order.subtotal if updated_items else order.udhaar_added
            if udhaar_gross > 0:
                new_ledger_entries.append(
                    LedgerEntry(
                        id=f"led_{uuid.uuid4().hex[:8]}",
                        customer_id=cid,
                        customer_name=cname,
                        entry_type="udhaar",
                        amount=udhaar_gross,
                        note=note_text,
                        order_id=order.id,
                        source=order.source,
                        created_at=now_iso,
                    ).model_dump()
                )
            if order.payment_received > 0:
                new_ledger_entries.append(
                    LedgerEntry(
                        id=f"led_{uuid.uuid4().hex[:8]}",
                        customer_id=cid,
                        customer_name=cname,
                        entry_type="payment",
                        amount=order.payment_received,
                        note=f"Payment with order: {note_text}",
                        order_id=order.id,
                        source=order.source,
                        created_at=now_iso,
                    ).model_dump()
                )
        elif not updated_items and order.payment_received > 0:
            new_ledger_entries.append(
                LedgerEntry(
                    id=f"led_{uuid.uuid4().hex[:8]}",
                    customer_id=cid,
                    customer_name=cname,
                    entry_type="payment",
                    amount=order.payment_received,
                    note=note_text,
                    order_id=order.id,
                    source=order.source,
                    created_at=now_iso,
                ).model_dump()
            )
        elif order.subtotal > 0:
            new_ledger_entries.append(
                LedgerEntry(
                    id=f"led_{uuid.uuid4().hex[:8]}",
                    customer_id=cid,
                    customer_name=cname,
                    entry_type="cash_order",
                    amount=order.subtotal,
                    note=note_text,
                    order_id=order.id,
                    source=order.source,
                    created_at=now_iso,
                ).model_dump()
            )
    elif order.subtotal > 0:
        new_ledger_entries.append(
            LedgerEntry(
                id=f"led_{uuid.uuid4().hex[:8]}",
                customer_id="walk_in",
                customer_name=order.customer_name or "Walk-in Customer",
                entry_type="cash_order",
                amount=order.subtotal,
                note=req.note or order.raw_text,
                order_id=order.id,
                source=order.source,
                created_at=now_iso,
            ).model_dump()
        )

    # Persist order, ledger, and customer balance update
    store.update(
        "orders",
        lambda rows: [order.model_dump() if r["id"] == order.id else r for r in rows],
    )
    if new_ledger_entries:
        store.update("ledger", lambda rows: [*rows, *new_ledger_entries])

    updated_holder: list[Customer] = []
    if customer_dict is not None:
        today = date.today()

        def _update_cust(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
            out = []
            for row in rows:
                if row["id"] != customer_dict["id"]:
                    out.append(row)
                    continue
                cust = Customer(**row)
                delta = 0.0
                for ent in new_ledger_entries:
                    if ent["entry_type"] == "udhaar":
                        delta += ent["amount"]
                    elif ent["entry_type"] == "payment":
                        delta -= ent["amount"]
                cust.balance = max(0.0, round(cust.balance + delta, 2))
                if any(e["entry_type"] == "payment" for e in new_ledger_entries):
                    cust.last_payment_date = today.isoformat()
                    cust.due_date = (today + timedelta(days=cust.due_days)).isoformat()
                    cust.skip_count = 0
                    cust.next_due_auto_set = False
                    cust.needs_decision = False
                elif cust.balance > 0 and not cust.due_date:
                    cust.due_date = (today + timedelta(days=cust.due_days)).isoformat()
                updated_holder.append(cust)
                out.append(cust.model_dump())
            return out

        store.update("customers", _update_cust)

    updated_customer = updated_holder[0] if updated_holder else None

    shop_name = store.read("settings").get("shop_name", "Apni Kirana Dukaan")
    draft = _build_confirmation_draft(
        order, shop_name, updated_customer.balance if updated_customer else None
    )

    return {
        "order": order.model_dump(),
        "customer": updated_customer.model_dump() if updated_customer else None,
        "ledger_entries": new_ledger_entries,
        "confirmation_draft": draft,
    }


@router.post("/orders/{order_id}/reject", response_model=Order)
def reject_order(order_id: str) -> Order:
    store = get_store()
    rejected: list[Order] = []

    def _mutate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out = []
        for row in rows:
            if row["id"] == order_id:
                ord_obj = Order(**row)
                if ord_obj.status in {"approved", "packing", "done"}:
                    raise HTTPException(status_code=409, detail="Approved order cannot be rejected")
                ord_obj.status = "rejected"
                ord_obj.trace.append(
                    TraceStep(step="reject", status="ok", detail="Rejected by owner")
                )
                rejected.append(ord_obj)
                out.append(ord_obj.model_dump())
            else:
                out.append(row)
        return out

    store.update("orders", _mutate)
    if not rejected:
        raise HTTPException(status_code=404, detail="Order not found")
    return rejected[0]


@router.patch("/orders/{order_id}/packing", response_model=Order)
def update_packing_status(order_id: str, payload: PackingUpdateRequest) -> Order:
    store = get_store()
    updated: list[Order] = []

    def _mutate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out = []
        for row in rows:
            if row["id"] == order_id:
                ord_obj = Order(**row)
                if ord_obj.status not in {"approved", "packing", "done"}:
                    raise HTTPException(status_code=400, detail="Only approved orders can be packed")
                ord_obj.status = payload.status
                updated.append(ord_obj)
                out.append(ord_obj.model_dump())
            else:
                out.append(row)
        return out

    store.update("orders", _mutate)
    if not updated:
        raise HTTPException(status_code=404, detail="Order not found")
    return updated[0]


@router.post("/orders/{order_id}/clarify", response_model=MessageResponse)
def clarify_order(order_id: str, payload: ClarifyOrderRequest) -> MessageResponse:
    """Resolve a pending clarification on an order via tap, voice, or typed reply."""
    settings_data = get_store().read("settings")
    should_speak = (payload.input_type == "voice") or bool(settings_data.get("always_speak", False))
    try:
        return process_clarification_reply(
            order_id=order_id,
            answer=payload.answer,
            should_speak=should_speak,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/guided/options")
def get_guided_options() -> dict[str, Any]:
    """Return customers, catalog items, and LLM status for the guided-entry fallback UI."""
    store = get_store()
    return {
        "customers": store.read("customers"),
        "price_list": store.read("price_list"),
        "llm_status": LLMClient().status(),
    }


@router.post("/orders/guided", response_model=MessageResponse, status_code=201)
def create_guided_order(payload: GuidedEntryRequest) -> MessageResponse:
    """Create a pending_approval order directly from picked customer/items/amounts when LLM is unavailable."""
    if not payload.items and payload.payment_amount <= 0 and payload.explicit_udhaar_amount <= 0:
        raise HTTPException(
            status_code=400,
            detail="Add at least one item, payment amount, or udhaar amount",
        )

    store = get_store()
    customers_rows = store.read("customers")
    price_rows = store.read("price_list")
    price_map = {p["id"]: PriceItem(**p) for p in price_rows}

    customer: Customer | None = None
    if payload.customer_id:
        match = next((c for c in customers_rows if c["id"] == payload.customer_id), None)
        if match is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        customer = Customer(**match)

    order_items: list[OrderItem] = []
    for entry in payload.items:
        cat_item = price_map.get(entry.item_id)
        if cat_item is None:
            raise HTTPException(status_code=404, detail=f"Catalog item not found: {entry.item_id}")
        order_items.append(
            price_order_item(
                matched_item=cat_item,
                raw_name=cat_item.name,
                quantity=entry.quantity,
                unit=entry.unit,
                confidence=1.0,
            )
        )

    totals = compute_totals(
        items=order_items,
        payment_amount=payload.payment_amount,
        explicit_udhaar_amount=payload.explicit_udhaar_amount,
        is_udhaar=payload.is_udhaar,
    )

    requires_customer = (
        payload.is_udhaar
        or totals.udhaar_added > 0
        or (not order_items and totals.payment_received > 0)
    )
    if requires_customer and customer is None:
        raise HTTPException(
            status_code=400,
            detail="Please select a customer for udhaar or payment entries",
        )

    credit = check_customer_credit(customer, new_udhaar=totals.udhaar_added)
    source: SourceType = f"{payload.channel}_{payload.input_type}"  # type: ignore[assignment]
    raw_summary = payload.note.strip() or (
        ", ".join(f"{i.quantity:g} {i.unit} {i.name}" for i in order_items)
        or f"Payment Rs {totals.payment_received:.0f} / Udhaar Rs {totals.udhaar_added:.0f}"
    )

    now_iso = utc_now_iso()
    trace = [
        TraceStep(
            step="guided_entry",
            status="ok",
            detail=f"Manual guided entry created (items={len(order_items)}, subtotal=Rs {totals.subtotal:.0f})",
            timestamp=now_iso,
        ),
        TraceStep(
            step="credit_check",
            status="warning" if credit.warning else "ok",
            detail=credit.warning or "Within credit limit and not overdue",
            timestamp=now_iso,
        ),
    ]

    order = Order(
        id=f"ord_{uuid.uuid4().hex[:8]}",
        customer_id=customer.id if customer else None,
        customer_name=customer.name if customer else "Walk-in Customer",
        items=order_items,
        subtotal=totals.subtotal,
        payment_received=totals.payment_received,
        udhaar_added=totals.udhaar_added,
        is_udhaar=payload.is_udhaar or totals.udhaar_added > 0,
        status="pending_approval",
        source=source,
        raw_text=raw_summary,
        normalized_text=raw_summary,
        is_overdue=credit.is_overdue,
        overdue_warning=credit.warning,
        trace=trace,
    )

    store.update("orders", lambda rows: [order.model_dump(), *rows])

    settings_data = store.read("settings")
    should_speak = (payload.input_type == "voice") or bool(settings_data.get("always_speak", False))
    who = order.customer_name or "Walk-in Customer"

    return MessageResponse(
        order=order,
        reply_en=f"Guided entry ready for {who}: total Rs {order.subtotal:.0f}. Please approve.",
        reply_hi=f"{who} ki guided entry taiyar hai: kul Rs {order.subtotal:.0f}. Kripya approve karein.",
        should_speak=should_speak,
        needs_clarification=False,
        llm_status=LLMClient().status()["status"],
        trace=trace,
    )


@router.get("/ledger", response_model=list[LedgerEntry])
def list_ledger(customer_id: str | None = Query(default=None)) -> list[LedgerEntry]:
    rows = get_store().read("ledger")
    entries = [LedgerEntry(**row) for row in rows]
    if customer_id:
        entries = [e for e in entries if e.customer_id == customer_id]
    return list(reversed(entries))
