"""Structured order/payment extraction via LLM with schema validation and one retry."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from pydantic import ValidationError

from app.models import Customer, ExtractionResult, PriceItem
from app.pipeline.llm import LLMClient
from app.pipeline.translit import normalize_digits

_SYSTEM_PROMPT = """You extract kirana shop orders and udhaar/payment entries into strict JSON.
Return ONLY a JSON object matching this exact schema:
{
  "intent": "order" | "payment" | "order_and_payment" | "unknown",
  "customer_name": string or null,
  "items": [{"item_name": string, "quantity": number (> 0), "unit": string or null}],
  "payment_amount": number (>= 0),
  "udhaar_amount": number (>= 0),
  "is_udhaar": boolean,
  "notes": string or null
}
Rules:
- Support Hindi, Hinglish (Roman), Devanagari, and English.
- Resolve self-corrections (e.g. "2 kilo chawal nahi 3 kilo chawal" -> quantity 3).
- Do NOT compute prices or totals; extract quantities, items, and spoken amounts only.
- If the message mentions credit/udhaar/baaki/khata/likh lo, set is_udhaar=true."""


@dataclass(frozen=True)
class ExtractionOutcome:
    ok: bool
    extraction: ExtractionResult | None
    used_llm: bool
    retried: bool
    should_queue: bool
    llm_status: str
    provider: str
    raw_llm_output: str | None = None
    error: str | None = None


def build_extraction_prompt(
    raw_text: str,
    customers: list[Customer],
    price_list: list[PriceItem],
) -> str:
    """Build a compact extraction prompt using digit-normalised natural text."""
    clean_input = normalize_digits(raw_text).strip()
    customer_names = ", ".join(c.name for c in customers[:20])
    item_names = ", ".join(f"{i.name} ({i.unit})" for i in price_list[:35])
    return (
        f"Known customers: {customer_names}\n"
        f"Catalog items: {item_names}\n\n"
        f"Message: {clean_input}\n"
        "Output JSON only:"
    )


def _strip_json_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1]
    return cleaned


def parse_and_validate_json(raw_output: str) -> ExtractionResult:
    """Parse raw LLM output as JSON and validate against ExtractionResult."""
    candidate = _strip_json_fences(raw_output)
    data = json.loads(candidate)
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        cleaned_items = []
        for entry in data["items"]:
            if isinstance(entry, dict) and str(entry.get("item_name", "")).strip():
                qty = entry.get("quantity", 1)
                if isinstance(qty, (int, float)) and qty > 0:
                    cleaned_items.append(entry)
        data["items"] = cleaned_items
    return ExtractionResult.model_validate(data)


def extract_order_intent(
    raw_text: str,
    customers: list[Customer],
    price_list: list[PriceItem],
    llm_client: LLMClient | None = None,
) -> ExtractionOutcome:
    """Extract structured order/payment JSON via LLM with 1 retry; flag for queue if unavailable."""
    client = llm_client or LLMClient()
    prompt = build_extraction_prompt(raw_text, customers, price_list)

    first = client.generate(prompt, system=_SYSTEM_PROMPT, json_mode=True, temperature=0.0)
    if not first.ok:
        return ExtractionOutcome(
            ok=False,
            extraction=None,
            used_llm=False,
            retried=False,
            should_queue=True,
            llm_status=first.status,
            provider=first.provider,
            error=first.error,
        )

    try:
        parsed = parse_and_validate_json(first.text)
        return ExtractionOutcome(
            ok=True,
            extraction=parsed,
            used_llm=True,
            retried=False,
            should_queue=False,
            llm_status=first.status,
            provider=first.provider,
            raw_llm_output=first.text,
        )
    except (json.JSONDecodeError, ValidationError, ValueError) as first_err:
        retry_prompt = (
            f"{prompt}\n\n"
            f"Previous output was invalid ({first_err}).\n"
            f"Previous output: {first.text}\n"
            "Fix the output and return ONLY valid JSON matching the schema:"
        )
        second = client.generate(retry_prompt, system=_SYSTEM_PROMPT, json_mode=True, temperature=0.0)
        if second.ok:
            try:
                parsed = parse_and_validate_json(second.text)
                return ExtractionOutcome(
                    ok=True,
                    extraction=parsed,
                    used_llm=True,
                    retried=True,
                    should_queue=False,
                    llm_status=second.status,
                    provider=second.provider,
                    raw_llm_output=second.text,
                )
            except (json.JSONDecodeError, ValidationError, ValueError) as second_err:
                return ExtractionOutcome(
                    ok=False,
                    extraction=None,
                    used_llm=False,
                    retried=True,
                    should_queue=True,
                    llm_status=second.status,
                    provider=second.provider,
                    raw_llm_output=second.text,
                    error=str(second_err),
                )

        return ExtractionOutcome(
            ok=False,
            extraction=None,
            used_llm=False,
            retried=True,
            should_queue=True,
            llm_status=second.status,
            provider=second.provider,
            raw_llm_output=first.text,
            error=str(first_err),
        )
