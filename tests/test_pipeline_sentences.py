"""End-to-end pipeline tests across 24 spoken and typed sentences in Roman, Devanagari, and English."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.config import get_settings
from app.models import MessageRequest
from app.pipeline.llm import LLMClient, LLMResponse
from app.pipeline.orchestrator import process_message
from app.store import JsonStore

SEED_DIR = Path(__file__).resolve().parent.parent / "seed"


class _StubLLM(LLMClient):
    def __init__(self, json_payload: dict) -> None:
        super().__init__(get_settings())
        self._text = json.dumps(json_payload)

    def generate(self, prompt: str, **kwargs) -> LLMResponse:
        return LLMResponse(ok=True, text=self._text, provider="groq", status="ready")


SENTENCE_CASES = [
    # 1. Counter voice, mixed payment + udhaar (Roman Hinglish)
    (
        "Ramesh ne 200 diye aur 300 ka saman udhaar",
        "counter",
        "voice",
        None,
        {"intent": "order_and_payment", "customer_name": "Ramesh", "items": [], "payment_amount": 200, "udhaar_amount": 300, "is_udhaar": True},
        {"customer_id": "cust_ramesh", "subtotal": 300.0, "payment_received": 200.0, "udhaar_added": 300.0, "status": "pending_approval", "should_speak": True},
    ),
    # 2. Customer voice, Roman Hinglish
    (
        "bhaiya 2 kilo aata aur ek tel bhej dena",
        "customer",
        "voice",
        "cust_kavita",
        {"intent": "order", "customer_name": None, "items": [{"item_name": "aata", "quantity": 2, "unit": "kg"}, {"item_name": "tel", "quantity": 1, "unit": None}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_kavita", "subtotal": 249.0, "status": "pending_approval", "should_speak": True},
    ),
    # 3. Ambiguous Sarma ji typo + self-correction
    (
        "Sarma ji bol raha hoon, do kilo chawal nahi teen kilo chawal bhej do",
        "customer",
        "voice",
        None,
        {"intent": "order", "customer_name": "Sarma ji", "items": [{"item_name": "chawal", "quantity": 3, "unit": "kg"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": True},
        {"customer_id": None, "subtotal": 225.0, "status": "pending_clarification", "needs_clarification": True},
    ),
    # 4. Devanagari script with Hindi number + packet
    (
        "इमरान: डेढ़ किलो चीनी और दो पैकेट मैगी दे देना",
        "customer",
        "text",
        None,
        {"intent": "order", "customer_name": "इमरान", "items": [{"item_name": "चीनी", "quantity": 1.5, "unit": "kg"}, {"item_name": "मैगी", "quantity": 2, "unit": "packet"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_imran", "subtotal": 97.0, "status": "pending_approval", "should_speak": False},
    ),
    # 5. Devanagari digits + payment only
    (
        "रमेश ने २०० रुपये जमा किये",
        "counter",
        "text",
        None,
        {"intent": "payment", "customer_name": "रमेश", "items": [], "payment_amount": 200, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_ramesh", "subtotal": 0.0, "payment_received": 200.0, "udhaar_added": 0.0, "status": "pending_approval"},
    ),
    # 6. Typo "ata" and "biskut"
    (
        "Sunita ko 5 kilo ata aur 4 packet biskut",
        "counter",
        "text",
        None,
        {"intent": "order", "customer_name": "Sunita", "items": [{"item_name": "ata", "quantity": 5, "unit": "kg"}, {"item_name": "biskut", "quantity": 4, "unit": "packet"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_sunita", "subtotal": 250.0, "status": "pending_approval"},
    ),
    # 7. Typo "chaval" and "panir"
    (
        "Meena ji 2 kilo chaval aur 2 packet panir udhaar",
        "counter",
        "voice",
        None,
        {"intent": "order", "customer_name": "Meena ji", "items": [{"item_name": "chaval", "quantity": 2, "unit": "kg"}, {"item_name": "panir", "quantity": 2, "unit": "packet"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": True},
        {"customer_id": "cust_meena", "subtotal": 330.0, "udhaar_added": 330.0, "status": "pending_approval"},
    ),
    # 8. Overdue customer (Anil Yadav) warning flag
    (
        "Anil Yadav ko 1 kilo toor dal udhaar likh lo",
        "counter",
        "voice",
        None,
        {"intent": "order", "customer_name": "Anil Yadav", "items": [{"item_name": "toor dal", "quantity": 1, "unit": "kg"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": True},
        {"customer_id": "cust_anil", "subtotal": 150.0, "is_overdue": True, "status": "pending_approval"},
    ),
    # 9. English customer typed order with unit conversion (500 gram)
    (
        "Send 500 gram moong dal and 2 litres milk please",
        "customer",
        "text",
        "cust_kavita",
        {"intent": "order", "customer_name": None, "items": [{"item_name": "moong dal", "quantity": 500, "unit": "gram"}, {"item_name": "milk", "quantity": 2, "unit": "litre"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_kavita", "subtotal": 197.0, "status": "pending_approval"},
    ),
    # 10. English unit conversion (500 ml oil)
    (
        "Imran took 500 ml mustard oil and 1 kg salt",
        "counter",
        "text",
        None,
        {"intent": "order", "customer_name": "Imran", "items": [{"item_name": "mustard oil", "quantity": 500, "unit": "ml"}, {"item_name": "salt", "quantity": 1, "unit": "kg"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_imran", "subtotal": 110.5, "status": "pending_approval"},
    ),
    # 11. Half-dozen eggs (6 pieces)
    (
        "Suresh Sharma ke liye 6 piece anda",
        "counter",
        "voice",
        None,
        {"intent": "order", "customer_name": "Suresh Sharma", "items": [{"item_name": "anda", "quantity": 6, "unit": "piece"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_suresh_sharma", "subtotal": 42.0, "status": "pending_approval"},
    ),
    # 12. Pao kilo (0.25 kg) paneer/aata
    (
        "Mahesh Sharma ne 250 gram chana dal li",
        "counter",
        "text",
        None,
        {"intent": "order", "customer_name": "Mahesh Sharma", "items": [{"item_name": "chana dal", "quantity": 250, "unit": "gram"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_mahesh_sharma", "subtotal": 23.75, "status": "pending_approval"},
    ),
    # 13. Partial payment on itemized udhaar
    (
        "Kavita ne 2 kilo refined oil liya, 100 diye baaki udhaar",
        "counter",
        "voice",
        None,
        {"intent": "order_and_payment", "customer_name": "Kavita", "items": [{"item_name": "refined oil", "quantity": 2, "unit": "litre"}], "payment_amount": 100, "udhaar_amount": 0, "is_udhaar": True},
        {"customer_id": "cust_kavita", "subtotal": 290.0, "payment_received": 100.0, "udhaar_added": 190.0, "status": "pending_approval"},
    ),
    # 14. Walk-in cash counter order (no customer needed)
    (
        "1 packet brown bread and 1 Colgate toothpaste cash",
        "counter",
        "text",
        None,
        {"intent": "order", "customer_name": None, "items": [{"item_name": "brown bread", "quantity": 1, "unit": "packet"}, {"item_name": "colgate", "quantity": 1, "unit": "piece"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": None, "subtotal": 105.0, "payment_received": 105.0, "status": "pending_approval"},
    ),
    # 15. Hindi spoken transcript with dedh sau payment
    (
        "Yadav ji ne dedh sau rupaye UPI kiye",
        "counter",
        "voice",
        None,
        {"intent": "payment", "customer_name": "Yadav ji", "items": [], "payment_amount": 150, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_anil", "payment_received": 150.0, "is_overdue": True, "status": "pending_approval"},
    ),
    # 16. Hindi spoken transcript with sawa do sau udhaar
    (
        "Gupta ji ke khate mein sawa do sau likh do",
        "counter",
        "voice",
        None,
        {"intent": "order", "customer_name": "Gupta ji", "items": [], "payment_amount": 0, "udhaar_amount": 225, "is_udhaar": True},
        {"customer_id": "cust_meena", "subtotal": 225.0, "udhaar_added": 225.0, "status": "pending_approval"},
    ),
    # 17. Self-correction on item in customer chat
    (
        "haldi nahi lal mirch 2 packet aur 1 jeera bhej do",
        "customer",
        "voice",
        "cust_ramesh",
        {"intent": "order", "customer_name": None, "items": [{"item_name": "lal mirch", "quantity": 2, "unit": "packet"}, {"item_name": "jeera", "quantity": 1, "unit": "packet"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_ramesh", "subtotal": 155.0, "status": "pending_approval"},
    ),
    # 18. Typo "maigee" + "dudh"
    (
        "1 litre dudh aur 3 packet maigee bhejna",
        "customer",
        "text",
        "cust_sunita",
        {"intent": "order", "customer_name": None, "items": [{"item_name": "dudh", "quantity": 1, "unit": "litre"}, {"item_name": "maigee", "quantity": 3, "unit": "packet"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_sunita", "subtotal": 108.0, "status": "pending_approval"},
    ),
    # 19. Devanagari item names in Hinglish sentence
    (
        "सुरेश शर्मा को 2 किलो पोहा और 1 पैकेट चाय पत्ती",
        "counter",
        "text",
        None,
        {"intent": "order", "customer_name": "सुरेश शर्मा", "items": [{"item_name": "पोहा", "quantity": 2, "unit": "kg"}, {"item_name": "चाय पत्ती", "quantity": 1, "unit": "packet"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_suresh_sharma", "subtotal": 228.0, "status": "pending_approval"},
    ),
    # 20. Household items in English + Hindi alias
    (
        "2 bath soap and 1 kg washing surf for Mahesh",
        "counter",
        "text",
        None,
        {"intent": "order", "customer_name": "Mahesh", "items": [{"item_name": "sabun", "quantity": 2, "unit": "piece"}, {"item_name": "surf", "quantity": 1, "unit": "kg"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_mahesh_sharma", "subtotal": 203.0, "status": "pending_approval"},
    ),
    # 21. Unknown item triggers clarification
    (
        "Ramesh ko 1 special_chutney de do",
        "counter",
        "text",
        None,
        {"intent": "order", "customer_name": "Ramesh", "items": [{"item_name": "special_chutney", "quantity": 1, "unit": None}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_ramesh", "status": "pending_clarification", "needs_clarification": True},
    ),
    # 22. Customer chat without customer_id triggers customer clarification
    (
        "2 packet dahi aur 1 dhaniya bhej do",
        "customer",
        "voice",
        None,
        {"intent": "order", "customer_name": None, "items": [{"item_name": "dahi", "quantity": 2, "unit": "packet"}, {"item_name": "dhaniya", "quantity": 1, "unit": "packet"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"subtotal": 108.0, "status": "pending_clarification", "needs_clarification": True},
    ),
    # 23. Devanagari spoken transcript with self-correction
    (
        "कविता: दो दर्जन नहीं एक दर्जन अंडा और दो पैकेट दही",
        "customer",
        "voice",
        None,
        {"intent": "order", "customer_name": "कविता", "items": [{"item_name": "अंडा", "quantity": 1, "unit": "dozen"}, {"item_name": "दही", "quantity": 2, "unit": "packet"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_kavita", "subtotal": 154.0, "status": "pending_approval"},
    ),
    # 24. Spice bundle with Hindi typo "jira"
    (
        "Imran bhai ko 1 haldi, 1 dhaniya, 1 jira",
        "counter",
        "text",
        None,
        {"intent": "order", "customer_name": "Imran", "items": [{"item_name": "haldi", "quantity": 1, "unit": "packet"}, {"item_name": "dhaniya", "quantity": 1, "unit": "packet"}, {"item_name": "jira", "quantity": 1, "unit": "packet"}], "payment_amount": 0, "udhaar_amount": 0, "is_udhaar": False},
        {"customer_id": "cust_imran", "subtotal": 138.0, "status": "pending_approval"},
    ),
]


@pytest.mark.parametrize(
    ("text", "channel", "input_type", "customer_id", "llm_json", "expected"),
    SENTENCE_CASES,
)
def test_pipeline_24_sentences(
    tmp_path: Path,
    text: str,
    channel: str,
    input_type: str,
    customer_id: str | None,
    llm_json: dict,
    expected: dict,
) -> None:
    store = JsonStore(data_dir=tmp_path / "data", seed_dir=SEED_DIR)
    store.ensure_initialized()

    req = MessageRequest(
        text=text,
        channel=channel,  # type: ignore[arg-type]
        input_type=input_type,  # type: ignore[arg-type]
        customer_id=customer_id,
    )
    res = process_message(req, store=store, llm_client=_StubLLM(llm_json))
    assert res.queued is False
    assert res.order is not None
    assert res.order.source == f"{channel}_{input_type}"

    for key, val in expected.items():
        if key in {"should_speak", "needs_clarification"}:
            assert getattr(res, key) == val
        else:
            assert getattr(res.order, key) == val
