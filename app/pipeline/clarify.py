"""Clarification question builder and answer resolver (max 2 questions, then hand to owner)."""

from __future__ import annotations

import uuid

from app.models import (
    ClarificationOption,
    ClarificationQuestion,
    Customer,
    Order,
    OrderItem,
    PriceItem,
    TraceStep,
)
from app.pipeline.credit import check_customer_credit
from app.pipeline.matcher import match_customer, match_item
from app.pipeline.pricing import compute_totals, price_order_item
from app.pipeline.translit import devanagari_to_roman

MAX_CLARIFICATIONS = 2


def build_clarifications(
    *,
    matched_customer: Customer | None,
    customer_candidates: list[Customer],
    customer_ambiguous: bool,
    order_items: list[OrderItem],
    item_candidates_map: dict[int, list[PriceItem]],
    requires_customer: bool,
) -> list[ClarificationQuestion]:
    """Build at most 2 targeted clarification questions for ambiguous/missing fields."""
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
                prompt_hi="Kaun se Sharma ji / grahak hain? Sahi naam chunein.",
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
                    ClarificationOption(
                        id=c.id,
                        label=f"{c.name} ({c.locality})" if c.locality else c.name,
                        value=c.id,
                    )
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
                    prompt_en=f"Could not match '{item.raw_name}'. Please pick or name the item.",
                    prompt_hi=f"'{item.raw_name}' list mein nahi mila. Sahi saman batayein.",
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
    return questions[:MAX_CLARIFICATIONS]


def _resolve_customer_reply(
    answer: str,
    question: ClarificationQuestion,
    customers: list[Customer],
) -> tuple[Customer | None, bool, list[Customer]]:
    clean = devanagari_to_roman(answer).strip().lower()
    if not clean:
        return None, False, []

    # 1. Exact ID match (from tap option value)
    by_id = next((c for c in customers if c.id.lower() == clean), None)
    if by_id is not None:
        return by_id, False, [by_id]

    # 2. Match against offered candidates by name, locality, or alias
    candidate_ids = {opt.value for opt in question.options}
    pool = [c for c in customers if c.id in candidate_ids] if candidate_ids else customers
    for cust in pool:
        if cust.locality and clean in cust.locality.lower():
            return cust, False, [cust]

    cmatch = match_customer(answer, pool)
    if cmatch.matched is not None:
        return cmatch.matched, False, [cmatch.matched]
    if candidate_ids and pool != customers:
        cmatch_all = match_customer(answer, customers)
        return cmatch_all.matched, cmatch_all.ambiguous, cmatch_all.candidates
    return None, cmatch.ambiguous, cmatch.candidates


def _resolve_item_reply(
    answer: str,
    question: ClarificationQuestion,
    price_list: list[PriceItem],
) -> tuple[PriceItem | None, float, list[PriceItem]]:
    clean = devanagari_to_roman(answer).strip().lower()
    if not clean:
        return None, 0.0, []

    by_id = next((p for p in price_list if p.id.lower() == clean), None)
    if by_id is not None:
        return by_id, 1.0, [by_id]

    candidate_ids = {opt.value for opt in question.options}
    pool = [p for p in price_list if p.id in candidate_ids] if candidate_ids else price_list
    imatch = match_item(answer, pool)
    if imatch.matched is not None:
        return imatch.matched, imatch.confidence, [imatch.matched]
    imatch_all = match_item(answer, price_list)
    return imatch_all.matched, imatch_all.confidence, imatch_all.candidates


def apply_clarification_answer(
    order: Order,
    answer: str,
    customers: list[Customer],
    price_list: list[PriceItem],
) -> Order:
    """Apply one clarification reply (tap, voice, or typed) and enforce max-2 limit."""
    if not order.clarifications:
        return order

    question = order.clarifications[0]
    remaining = list(order.clarifications[1:])

    matched_customer = (
        next((c for c in customers if c.id == order.customer_id), None)
        if order.customer_id
        else None
    )
    cust_ambiguous = False
    cust_candidates: list[Customer] = []
    item_candidates_map: dict[int, list[PriceItem]] = {}

    if question.field == "customer":
        cust, cust_ambiguous, cust_candidates = _resolve_customer_reply(answer, question, customers)
        if cust is not None:
            matched_customer = cust
            order.customer_id = cust.id
            order.customer_name = cust.name
            order.trace.append(
                TraceStep(
                    step="clarify",
                    status="ok",
                    detail=f"Clarified customer -> {cust.name}",
                )
            )
        else:
            order.trace.append(
                TraceStep(
                    step="clarify",
                    status="unresolved",
                    detail=f"Customer reply '{answer}' did not resolve uniquely",
                )
            )
    elif question.field == "item" and question.target_index is not None:
        idx = question.target_index
        if 0 <= idx < len(order.items):
            target = order.items[idx]
            resolved_item, conf, cands = _resolve_item_reply(answer, question, price_list)
            if resolved_item is not None:
                order.items[idx] = price_order_item(
                    matched_item=resolved_item,
                    raw_name=target.raw_name or target.name,
                    quantity=target.quantity,
                    unit=target.unit,
                    confidence=conf,
                )
                order.trace.append(
                    TraceStep(
                        step="clarify",
                        status="ok",
                        detail=f"Clarified item '{target.raw_name}' -> {resolved_item.name}",
                    )
                )
            else:
                item_candidates_map[idx] = cands
                order.trace.append(
                    TraceStep(
                        step="clarify",
                        status="unresolved",
                        detail=f"Item reply '{answer}' did not match catalog",
                    )
                )

    # Recompute deterministic totals and credit check after resolution
    explicit_udhaar = order.udhaar_added if not order.items else 0.0
    totals = compute_totals(
        items=order.items,
        payment_amount=order.payment_received,
        explicit_udhaar_amount=explicit_udhaar,
        is_udhaar=order.is_udhaar,
    )
    order.subtotal = totals.subtotal
    order.payment_received = totals.payment_received
    order.udhaar_added = totals.udhaar_added

    credit = check_customer_credit(matched_customer, new_udhaar=order.udhaar_added)
    order.is_overdue = credit.is_overdue
    order.overdue_warning = credit.warning

    # Rebuild remaining unresolved clarifications
    requires_customer = (
        order.is_udhaar
        or order.udhaar_added > 0
        or (not order.items and order.payment_received > 0)
        or order.source.startswith("customer_")
    )
    next_questions = build_clarifications(
        matched_customer=matched_customer,
        customer_candidates=cust_candidates,
        customer_ambiguous=cust_ambiguous,
        order_items=order.items,
        item_candidates_map=item_candidates_map,
        requires_customer=requires_customer,
    )

    # Keep any secondary pending question if not already re-added
    if not next_questions and remaining:
        # Check if remaining question is still relevant
        rem = remaining[0]
        if rem.field == "item" and rem.target_index is not None and not order.items[rem.target_index].matched:
            next_questions = [rem]

    if not next_questions:
        order.clarifications = []
        order.status = "pending_approval"
        return order

    if order.clarification_count >= MAX_CLARIFICATIONS:
        order.clarifications = []
        order.status = "pending_approval"
        order.trace.append(
            TraceStep(
                step="clarify",
                status="handed_to_owner",
                detail="Max 2 clarification questions reached; handed to owner for review",
            )
        )
        return order

    order.clarifications = next_questions
    order.clarification_count += 1
    order.status = "pending_clarification"
    return order
