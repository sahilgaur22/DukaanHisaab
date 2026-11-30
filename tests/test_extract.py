"""Tests for extraction prompt, JSON validation, single retry, and queue flagging."""

import json
from pathlib import Path

from app.config import get_settings
from app.models import Customer, PriceItem
from app.pipeline.extract import extract_order_intent
from app.pipeline.llm import LLMClient, LLMResponse

SEED_DIR = Path(__file__).resolve().parent.parent / "seed"


def _load_seed() -> tuple[list[Customer], list[PriceItem]]:
    customers = [Customer(**r) for r in json.loads((SEED_DIR / "customers.json").read_text(encoding="utf-8"))]
    items = [PriceItem(**r) for r in json.loads((SEED_DIR / "price_list.json").read_text(encoding="utf-8"))]
    return customers, items


class FakeLLM(LLMClient):
    def __init__(self, responses: list[LLMResponse]) -> None:
        super().__init__(get_settings())
        self._responses = list(responses)
        self.calls: list[str] = []

    def generate(self, prompt: str, **kwargs) -> LLMResponse:
        self.calls.append(prompt)
        if self._responses:
            return self._responses.pop(0)
        return LLMResponse(ok=False, provider="none", status="disabled")


def test_extract_valid_json_first_try() -> None:
    customers, items = _load_seed()
    fake = FakeLLM(
        [
            LLMResponse(
                ok=True,
                provider="groq",
                model="openai/gpt-oss-20b",
                status="ready",
                text='{"intent":"order","customer_name":"Kavita","items":[{"item_name":"aata","quantity":2,"unit":"kg"}],"payment_amount":0,"udhaar_amount":0,"is_udhaar":false}',
            )
        ]
    )
    out = extract_order_intent("2 kilo aata Kavita ko bhej do", customers, items, fake)
    assert out.ok is True
    assert out.used_llm is True
    assert out.retried is False
    assert out.should_queue is False
    assert len(fake.calls) == 1
    assert out.extraction is not None
    assert out.extraction.customer_name == "Kavita"
    assert out.extraction.items[0].quantity == 2


def test_extract_invalid_json_retries_once_and_succeeds() -> None:
    customers, items = _load_seed()
    fake = FakeLLM(
        [
            LLMResponse(ok=True, provider="ollama", status="ready", text="not valid json {"),
            LLMResponse(
                ok=True,
                provider="ollama",
                status="ready",
                text='```json\n{"intent":"payment","customer_name":"Ramesh","items":[],"payment_amount":200,"udhaar_amount":0,"is_udhaar":false}\n```',
            ),
        ]
    )
    out = extract_order_intent("Ramesh ne 200 diye", customers, items, fake)
    assert out.ok is True
    assert out.used_llm is True
    assert out.retried is True
    assert out.should_queue is False
    assert len(fake.calls) == 2
    assert out.extraction is not None
    assert out.extraction.intent == "payment"
    assert out.extraction.payment_amount == 200


def test_extract_two_failures_mark_for_queue() -> None:
    customers, items = _load_seed()
    fake = FakeLLM(
        [
            LLMResponse(ok=True, provider="ollama", status="ready", text="{bad"),
            LLMResponse(ok=True, provider="ollama", status="ready", text="{still bad"),
        ]
    )
    out = extract_order_intent("bhaiya 2 kilo aata aur ek tel bhej do", customers, items, fake)
    assert out.ok is False
    assert out.used_llm is False
    assert out.retried is True
    assert out.should_queue is True
    assert out.extraction is None
    assert len(fake.calls) == 2


def test_extract_offline_llm_marks_for_queue() -> None:
    customers, items = _load_seed()
    fake = FakeLLM(
        [
            LLMResponse(
                ok=False,
                provider="ollama",
                status="model loading",
                error="Connection refused",
            )
        ]
    )
    out = extract_order_intent("Ramesh ne 200 diye aur 300 ka saman udhaar", customers, items, fake)
    assert out.ok is False
    assert out.used_llm is False
    assert out.retried is False
    assert out.should_queue is True
    assert out.llm_status == "model loading"
    assert out.extraction is None
