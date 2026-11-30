"""Single /api/message entry point and offline queue endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.models import MessageRequest, MessageResponse
from app.pipeline.orchestrator import flush_message_queue, process_message
from app.store import get_store

router = APIRouter(prefix="/api", tags=["message", "queue"])


@router.post("/message", response_model=MessageResponse)
def submit_message(payload: MessageRequest) -> MessageResponse:
    """Process a spoken or typed message from counter or customer chat."""
    try:
        return process_message(payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/queue")
def list_queue() -> list[dict[str, Any]]:
    """Return queued and processed offline messages."""
    return get_store().read("message_queue")


@router.post("/queue/flush")
def flush_queue() -> dict[str, Any]:
    """Process queued messages into Pending Approvals if an LLM is reachable."""
    return flush_message_queue()
