"""Tests for /api/message entry point, orchestrator, trace, and offline queue."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app
from app.pipeline.llm import LLMClient, LLMResponse
from app.pipeline.orchestrator import flush_message_queue
from app.store import get_store


def test_message_pipeline_counter_voice_and_customer_text(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "fake-key")

    # Mock LLM responses for two different channel inputs
    responses = [
        '{"intent":"order_and_payment","customer_name":"Ramesh","items":[],"payment_amount":200,"udhaar_amount":300,"is_udhaar":true}',
        '{"intent":"order","customer_name":null,"items":[{"item_name":"aata","quantity":2,"unit":"kg"},{"item_name":"tel","quantity":1,"unit":null}],"payment_amount":0,"udhaar_amount":0,"is_udhaar":false}',
    ]

    def fake_generate(self, prompt: str, **kwargs) -> LLMResponse:
        return LLMResponse(
            ok=True,
            text=responses.pop(0),
            provider="groq",
            model="openai/gpt-oss-20b",
            status="ready",
        )

    monkeypatch.setattr(LLMClient, "generate", fake_generate)

    with TestClient(create_app()) as client:
        # 1. Counter voice note
        r1 = client.post(
            "/api/message",
            json={
                "text": "Ramesh ne 200 diye aur 300 ka saman udhaar",
                "channel": "counter",
                "input_type": "voice",
            },
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["should_speak"] is True
        assert d1["queued"] is False
        assert d1["order"]["source"] == "counter_voice"
        assert d1["order"]["customer_id"] == "cust_ramesh"
        assert d1["order"]["payment_received"] == 200.0
        assert d1["order"]["udhaar_added"] == 300.0
        assert d1["order"]["status"] == "pending_approval"
        assert [s["step"] for s in d1["trace"]][:3] == ["input", "extract", "match_customer"]

        # 2. Customer typed message with explicit customer_id
        r2 = client.post(
            "/api/message",
            json={
                "text": "bhaiya 2 kilo aata aur ek tel bhej dena",
                "channel": "customer",
                "input_type": "text",
                "customer_id": "cust_anil",
            },
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["should_speak"] is False
        assert d2["order"]["source"] == "customer_text"
        # 2 * 42 + 1 * 165 = 249.0 computed deterministically by code
        assert d2["order"]["subtotal"] == 249.0
        assert d2["order"]["is_overdue"] is True
        assert "overdue" in d2["order"]["overdue_warning"].lower()


def test_offline_message_queues_and_flushes_to_pending_approvals(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LLM_PROVIDER", "none")

    with TestClient(create_app()) as client:
        r_offline = client.post(
            "/api/message",
            json={
                "text": "Kavita ko 2 kilo chawal bhej do",
                "channel": "counter",
                "input_type": "text",
            },
        )
        assert r_offline.status_code == 200
        body = r_offline.json()
        assert body["queued"] is True
        assert body["order"] is None
        assert body["queue_id"] is not None

        queue = client.get("/api/queue").json()
        assert len(queue) == 1
        assert queue[0]["status"] == "queued"

        # Now bring a mocked LLM online and flush queue
        monkeypatch.setenv("LLM_PROVIDER", "groq")
        monkeypatch.setenv("GROQ_API_KEY", "fake-key")
        monkeypatch.setattr(
            LLMClient,
            "generate",
            lambda self, prompt, **kw: LLMResponse(
                ok=True,
                provider="groq",
                status="ready",
                text='{"intent":"order","customer_name":"Kavita","items":[{"item_name":"chawal","quantity":2,"unit":"kg"}],"payment_amount":0,"udhaar_amount":0,"is_udhaar":false}',
            ),
        )

        flush_res = client.post("/api/queue/flush")
        assert flush_res.status_code == 200
        assert flush_res.json()["processed"] == 1
        assert flush_res.json()["remaining"] == 0

        orders = get_store(get_settings()).read("orders")
        assert len(orders) == 1
        assert orders[0]["status"] == "pending_approval"
        assert orders[0]["customer_id"] == "cust_kavita"
        assert orders[0]["subtotal"] == 150.0
