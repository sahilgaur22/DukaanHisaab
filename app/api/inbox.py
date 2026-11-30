"""Owner inbox endpoints for Simulated WhatsApp customer messages."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.models import Order, QueuedMessage
from app.store import get_store

router = APIRouter(prefix="/api", tags=["inbox"])


@router.get("/inbox")
def get_customer_inbox() -> dict[str, Any]:
    """Return customer-channel orders and queued customer messages (Simulated WhatsApp)."""
    store = get_store()
    orders = [
        Order(**row).model_dump()
        for row in store.read("orders")
        if row.get("source") in {"customer_voice", "customer_text"}
    ]
    queued = [
        QueuedMessage(**row).model_dump()
        for row in store.read("message_queue")
        if row.get("source") in {"customer_voice", "customer_text"} and row.get("status") == "queued"
    ]
    pending_count = sum(
        1 for o in orders if o.get("status") in {"pending_approval", "pending_clarification"}
    )
    return {
        "label": "Simulated WhatsApp",
        "pending_count": pending_count + len(queued),
        "orders": orders,
        "queued": queued,
    }
