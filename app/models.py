"""Pydantic schemas for customers, price list, messages, orders, ledger, and reminders."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator


SourceType = Literal["counter_voice", "counter_text", "customer_voice", "customer_text"]
ChannelType = Literal["counter", "customer"]
InputType = Literal["voice", "text"]
OrderStatus = Literal[
    "pending_clarification",
    "pending_approval",
    "approved",
    "rejected",
    "packing",
    "done",
]
LedgerEntryType = Literal["udhaar", "payment", "cash_order"]
ReminderMode = Literal["manual", "auto"]
ReminderChannel = Literal["whatsapp", "sms", "copy", "telegram", "email"]
ReminderStatus = Literal["draft", "opened", "sent", "failed", "snoozed", "skipped"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class PriceItem(BaseModel):
    id: str
    name: str
    name_hi: str = ""
    aliases: list[str] = Field(default_factory=list)
    unit: str
    price_per_unit: float = Field(ge=0)
    category: str = "general"


class Customer(BaseModel):
    id: str
    name: str
    name_hi: str = ""
    aliases: list[str] = Field(default_factory=list)
    phone: str = ""
    locality: str = ""
    balance: float = Field(default=0.0, ge=0)
    credit_limit: float = Field(default=1500.0, ge=0)
    due_days: int = Field(default=30, ge=1)
    last_payment_date: str | None = None
    due_date: str | None = None
    reminder_mode: ReminderMode = "manual"
    last_reminder_date: str | None = None
    skip_count: int = Field(default=0, ge=0)
    next_due_auto_set: bool = False
    needs_decision: bool = False


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    name_hi: str = ""
    aliases: list[str] = Field(default_factory=list)
    phone: str = ""
    locality: str = ""
    credit_limit: float = Field(default=1500.0, ge=0)
    due_days: int = Field(default=30, ge=1)
    reminder_mode: ReminderMode = "manual"


class CustomerUpdate(BaseModel):
    phone: str | None = None
    locality: str | None = None
    credit_limit: float | None = Field(default=None, ge=0)
    due_days: int | None = Field(default=None, ge=1)
    due_date: str | None = None
    reminder_mode: ReminderMode | None = None
    next_due_auto_set: bool | None = None
    needs_decision: bool | None = None
    skip_count: int | None = Field(default=None, ge=0)


class MessageRequest(BaseModel):
    text: str = Field(min_length=1)
    channel: ChannelType = "counter"
    input_type: InputType = "text"
    customer_id: str | None = None
    order_id: str | None = None

    @field_validator("text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("text cannot be blank")
        return cleaned


class ExtractedItem(BaseModel):
    item_name: str = Field(min_length=1)
    quantity: float = Field(default=1.0, gt=0)
    unit: str | None = None


class ExtractionResult(BaseModel):
    intent: Literal["order", "payment", "order_and_payment", "unknown"] = "order"
    customer_name: str | None = None
    items: list[ExtractedItem] = Field(default_factory=list)
    payment_amount: float = Field(default=0.0, ge=0)
    udhaar_amount: float = Field(default=0.0, ge=0)
    is_udhaar: bool = False
    notes: str | None = None


class OrderItem(BaseModel):
    item_id: str | None = None
    name: str
    raw_name: str = ""
    quantity: float = Field(gt=0)
    unit: str = "unit"
    unit_price: float = Field(default=0.0, ge=0)
    line_total: float = Field(default=0.0, ge=0)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    matched: bool = True


class ClarificationOption(BaseModel):
    id: str
    label: str
    value: str


class ClarificationQuestion(BaseModel):
    id: str
    field: Literal["customer", "item", "payment_mode", "quantity"]
    prompt_en: str
    prompt_hi: str
    options: list[ClarificationOption] = Field(default_factory=list)
    target_index: int | None = None


class TraceStep(BaseModel):
    step: str
    status: str
    detail: str
    timestamp: str = Field(default_factory=utc_now_iso)


class Order(BaseModel):
    id: str
    customer_id: str | None = None
    customer_name: str | None = None
    items: list[OrderItem] = Field(default_factory=list)
    subtotal: float = Field(default=0.0, ge=0)
    payment_received: float = Field(default=0.0, ge=0)
    udhaar_added: float = Field(default=0.0, ge=0)
    is_udhaar: bool = False
    status: OrderStatus = "pending_approval"
    source: SourceType
    raw_text: str
    normalized_text: str = ""
    clarifications: list[ClarificationQuestion] = Field(default_factory=list)
    clarification_count: int = Field(default=0, ge=0)
    is_overdue: bool = False
    overdue_warning: str | None = None
    trace: list[TraceStep] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)
    approved_at: str | None = None


class MessageResponse(BaseModel):
    order: Order | None = None
    reply_en: str
    reply_hi: str
    should_speak: bool = False
    needs_clarification: bool = False
    clarifications: list[ClarificationQuestion] = Field(default_factory=list)
    queued: bool = False
    queue_id: str | None = None
    llm_status: str = "ready"
    trace: list[TraceStep] = Field(default_factory=list)


class QueuedMessage(BaseModel):
    id: str
    text: str
    channel: ChannelType = "counter"
    input_type: InputType = "text"
    customer_id: str | None = None
    source: SourceType
    status: Literal["queued", "processing", "processed", "failed"] = "queued"
    attempts: int = Field(default=0, ge=0)
    last_error: str | None = None
    order_id: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)
    processed_at: str | None = None


class LedgerEntry(BaseModel):
    id: str
    customer_id: str
    customer_name: str
    entry_type: LedgerEntryType
    amount: float = Field(ge=0)
    note: str = ""
    order_id: str | None = None
    source: SourceType
    created_at: str = Field(default_factory=utc_now_iso)


class Reminder(BaseModel):
    id: str
    customer_id: str
    customer_name: str
    amount: float = Field(ge=0)
    days_overdue: int = Field(default=0, ge=0)
    mode: ReminderMode = "manual"
    channel: ReminderChannel = "whatsapp"
    draft_text: str
    status: ReminderStatus = "draft"
    is_simulated: bool = True
    created_at: str = Field(default_factory=utc_now_iso)
    sent_at: str | None = None


class Notification(BaseModel):
    id: str
    customer_id: str
    customer_name: str
    kind: Literal[
        "due_today",
        "needs_date",
        "needs_decision",
        "auto_rescheduled",
        "reminder_sent",
    ]
    message_en: str
    message_hi: str
    due_date: str | None = None
    read: bool = False
    created_at: str = Field(default_factory=utc_now_iso)
