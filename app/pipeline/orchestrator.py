"""Order processing orchestrator, offline message queue, and agent trace."""

from __future__ import annotations

import uuid
from typing import Any

from app.models import (
    ClarificationOption,
    ClarificationQuestion,
    Customer,
    MessageRequest,
    MessageResponse,
    Order,
    OrderItem,
    PriceItem,
    QueuedMessage,
    SourceType,
    utc_now_iso,
)
from app.pipeline.credit import check_customer_credit
from app.pipeline.extract import extract_order_intent
from app.pipeline.llm import LLMClient
from app.pipeline.matcher import match_customer, match_item
from app.pipeline.numbers_hi import normalize_text
from app.pipeline.pricing import compute_totals, price_order_item
from app.pipeline.trace import TraceRecorder
from app.store import JsonStore, get_store


def _make_source(channel: str, input_type: str) -> SourceType:
    return f"{channel}_{input_type}"  # type: ignore[return-value]


def _enqueue_message(store: JsonStore, req: MessageRequest, error: str | None) -> QueuedMessage:
    item = QueuedMessage(
        id=f"q_{uuid.uuid4().hex[:8]}",
        text=req.text,
        channel=req.channel,
        input_type=req.input_type,
        customer_id=req.customer_id,
        source=_make_source(req.channel, req.input_type),
        status="queued",
        attempts=1,
        last_error=error,
    )
    store.update("message_queue", lambda rows: [*rows, item.model_dump()])
    return item


def _build_initial_clarifications(
    *,
    matched_customer: Customer | None,
    customer_candidates: list[Customer],
    customer_ambiguous: bool,
    order_items: list[OrderItem],
    item_candidates_map: dict[int, list[PriceItem]],
    requires_customer: bool,
) -> list[ClarificationQuestion]:
    questions: list[ClarificationQuestion] = []
    if customer_ambiguous and customer_candidates:
        options = [
            ClarificationOption(
                id=c.id,
                label=f"{c.name} ({c.locality})" if c.locality else c.name,
                value=c.id,
            )
            for c in customer_candidates
        ]
        questions.append(
            ClarificationQuestion(
                id=f"clr_{uuid.uuid4().hex[:6]}",
                field="customer",
                prompt_en="Multiple matching customers found. Which customer is this?",
                prompt_hi="Ek se zyada grahak mile. Kaun se grahak hain?",
                options=options,
            )
        )
    elif requires_customer and matched_customer is None:
        questions.append(
            ClarificationQuestion(
                id=f"clr_{uuid.uuid4().hex[:6]}",
                field="customer",
                prompt_en="Which customer is this order or payment for?",
                prompt_hi="Yeh order ya hisaab kis grahak ka hai?",
                options=[
                    ClarificationOption(id=c.id, label=c.name, value=c.id)
                    for c in customer_candidates
                ],
            )
        )

    for idx, item in enumerate(order_items):
        if not item.matched:
            cands = item_candidates_map.get(idx, [])
            questions.append(
                ClarificationQuestion(
                    id=f"clr_{uuid.uuid4().hex[:6]}",
                    field="item",
                    prompt_en=f"Could not match '{item.raw_name}'. Please pick the catalog item.",
                    prompt_hi=f"'{item.raw_name}' list mein nahi mila. Sahi item chunein.",
                    options=[
                        ClarificationOption(
                            id=p.id,
                            label=f"{p.name} (Rs {p.price_per_unit}/{p.unit})",
                            value=p.id,
                        )
                        for p in cands
                    ],
                    target_index=idx,
                )
            )
    return questions[:2]


def process_message(
    req: MessageRequest,
    *,
    store: JsonStore | None = None,
    llm_client: LLMClient | None = None,
    enqueue_if_offline: bool = True,
) -> MessageResponse:
    """Run the full voice/text pipeline: extract -> match -> price -> credit -> draft order."""
    active_store = store or get_store()
    active_llm = llm_client or LLMClient()
    trace = TraceRecorder()

    settings_data = active_store.read("settings")
    should_speak = (req.input_type == "voice") or bool(settings_data.get("always_speak", False))
    source = _make_source(req.channel, req.input_type)
    normalized = normalize_text(req.text)

    trace.add(
        "input",
        "ok",
        f"Received {source} message: '{req.text}'",
    )

    customers = [Customer(**c) for c in active_store.read("customers")]
    price_list = [PriceItem(**p) for p in active_store.read("price_list")]

    outcome = extract_order_intent(req.text, customers, price_list, active_llm)
    if outcome.should_queue or outcome.extraction is None:
        trace.add(
            "extract",
            "queued" if enqueue_if_offline else "failed",
            f"LLM unavailable ({outcome.llm_status}); {'queued for Pending Approvals' if enqueue_if_offline else 'retry pending'}",
        )
        queue_id: str | None = None
        if enqueue_if_offline:
            queued_item = _enqueue_message(active_store, req, outcome.error)
            queue_id = queued_item.id
        return MessageResponse(
            order=None,
            reply_en="Assistant is offline or loading. Your message is queued and will appear in Pending Approvals once processed.",
            reply_hi="Assistant abhi offline ya loading hai. Message queue mein save ho gaya hai, ready hote hi Pending Approvals mein aa jayega.",
            should_speak=should_speak,
            needs_clarification=False,
            queued=enqueue_if_offline,
            queue_id=queue_id,
            llm_status=outcome.llm_status,
            trace=trace.steps,
        )

    ext = outcome.extraction
    trace.add(
        "extract",
        "ok",
        f"Extracted via {outcome.provider} (retried={outcome.retried}): intent={ext.intent}, items={len(ext.items)}, payment={ext.payment_amount}",
    )

    # Customer resolution
    matched_customer: Customer | None = None
    cust_ambiguous = False
    cust_candidates: list[Customer] = []

    if req.customer_id:
        matched_customer = next((c for c in customers if c.id == req.customer_id), None)
        if matched_customer:
            trace.add("match_customer", "ok", f"Matched customer by ID: {matched_customer.name}")
    if matched_customer is None and ext.customer_name:
        cmatch = match_customer(ext.customer_name, customers)
        matched_customer = cmatch.matched
        cust_ambiguous = cmatch.ambiguous
        cust_candidates = cmatch.candidates
        trace.add(
            "match_customer",
            "ambiguous" if cust_ambiguous else ("ok" if matched_customer else "missing"),
            f"Query '{ext.customer_name}' -> matched={matched_customer.name if matched_customer else None}, confidence={cmatch.confidence} ({cmatch.level})",
        )
    elif matched_customer is None:
        trace.add("match_customer", "missing", "No customer specified in message")

    # Item matching + deterministic pricing
    order_items: list[OrderItem] = []
    item_candidates_map: dict[int, list[PriceItem]] = {}
    for idx, ext_item in enumerate(ext.items):
        imatch = match_item(ext_item.item_name, price_list)
        priced = price_order_item(
            matched_item=imatch.matched,
            raw_name=ext_item.item_name,
            quantity=ext_item.quantity,
            unit=ext_item.unit,
            confidence=imatch.confidence,
        )
        order_items.append(priced)
        if not priced.matched:
            item_candidates_map[idx] = imatch.candidates
        trace.add(
            "match_item",
            "ok" if priced.matched else "unmatched",
            f"'{ext_item.item_name}' x{ext_item.quantity} -> {priced.name} (Rs {priced.line_total}, conf={imatch.confidence})",
        )

    totals = compute_totals(
        items=order_items,
        payment_amount=ext.payment_amount,
        explicit_udhaar_amount=ext.udhaar_amount,
        is_udhaar=ext.is_udhaar,
    )
    trace.add(
        "pricing",
        "ok",
        f"subtotal=Rs {totals.subtotal}, paid=Rs {totals.payment_received}, udhaar=Rs {totals.udhaar_added}",
    )

    credit = check_customer_credit(matched_customer, new_udhaar=totals.udhaar_added)
    trace.add(
        "credit_check",
        "warning" if credit.warning else "ok",
        credit.warning or "Within credit limit and not overdue",
    )

    requires_customer = ext.is_udhaar or totals.payment_received > 0 or totals.udhaar_added > 0 or req.channel == "customer"
    clarifications = _build_initial_clarifications(
        matched_customer=matched_customer,
        customer_candidates=cust_candidates,
        customer_ambiguous=cust_ambiguous,
        order_items=order_items,
        item_candidates_map=item_candidates_map,
        requires_customer=requires_customer,
    )

    status = "pending_clarification" if clarifications else "pending_approval"
    order = Order(
        id=f"ord_{uuid.uuid4().hex[:8]}",
        customer_id=matched_customer.id if matched_customer else None,
        customer_name=matched_customer.name if matched_customer else ext.customer_name,
        items=order_items,
        subtotal=totals.subtotal,
        payment_received=totals.payment_received,
        udhaar_added=totals.udhaar_added,
        is_udhaar=ext.is_udhaar or totals.udhaar_added > 0,
        status=status,
        source=source,
        raw_text=req.text,
        normalized_text=normalized,
        clarifications=clarifications,
        clarification_count=1 if clarifications else 0,
        is_overdue=credit.is_overdue,
        overdue_warning=credit.warning,
        trace=trace.steps,
    )

    active_store.update("orders", lambda rows: [order.model_dump(), *rows])

    if clarifications:
        first_q = clarifications[0]
        reply_en = first_q.prompt_en
        reply_hi = first_q.prompt_hi
    else:
        who = order.customer_name or "Walk-in customer"
        reply_en = (
            f"Draft ready for {who}: total Rs {order.subtotal:.0f}, "
            f"paid Rs {order.payment_received:.0f}, udhaar Rs {order.udhaar_added:.0f}. Please approve."
        )
        reply_hi = (
            f"{who} ka draft taiyar hai: kul Rs {order.subtotal:.0f}, "
            f"jama Rs {order.payment_received:.0f}, udhaar Rs {order.udhaar_added:.0f}. Kripya approve karein."
        )

    return MessageResponse(
        order=order,
        reply_en=reply_en,
        reply_hi=reply_hi,
        should_speak=should_speak,
        needs_clarification=bool(clarifications),
        clarifications=clarifications,
        queued=False,
        llm_status=outcome.llm_status,
        trace=trace.steps,
    )


def flush_message_queue(
    *,
    store: JsonStore | None = None,
    llm_client: LLMClient | None = None,
) -> dict[str, Any]:
    """Process queued offline messages into Pending Approvals when an LLM is ready."""
    active_store = store or get_store()
    active_llm = llm_client or LLMClient()

    queue_rows = active_store.read("message_queue")
    pending = [QueuedMessage(**row) for row in queue_rows if row.get("status") == "queued"]
    if not pending:
        return {"processed": 0, "remaining": 0, "order_ids": []}

    processed_ids: dict[str, tuple[str, str | None]] = {}
    failed_attempts: dict[str, str | None] = {}
    created_orders: list[str] = []

    for qm in pending:
        req = MessageRequest(
            text=qm.text,
            channel=qm.channel,
            input_type=qm.input_type,
            customer_id=qm.customer_id,
        )
        res = process_message(
            req,
            store=active_store,
            llm_client=active_llm,
            enqueue_if_offline=False,
        )
        if res.order is not None:
            processed_ids[qm.id] = (res.order.id, utc_now_iso())
            created_orders.append(res.order.id)
        else:
            failed_attempts[qm.id] = res.llm_status

    def _update_queue(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for row in rows:
            qid = row.get("id")
            if qid in processed_ids:
                order_id, done_at = processed_ids[qid]
                out.append(
                    {
                        **row,
                        "status": "processed",
                        "order_id": order_id,
                        "processed_at": done_at,
                        "attempts": int(row.get("attempts", 0)) + 1,
                    }
                )
            elif qid in failed_attempts:
                out.append(
                    {
                        **row,
                        "attempts": int(row.get("attempts", 0)) + 1,
                        "last_error": failed_attempts[qid],
                    }
                )
            else:
                out.append(row)
        return out

    updated = active_store.update("message_queue", _update_queue)
    remaining = sum(1 for row in updated if row.get("status") == "queued")
    return {
        "processed": len(created_orders),
        "remaining": remaining,
        "order_ids": created_orders,
    }
