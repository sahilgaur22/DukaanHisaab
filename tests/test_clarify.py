"""Tests for clarification flow: ambiguous customer/item resolution and max-2 handoff."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.pipeline.llm import LLMClient, LLMResponse


def test_ambiguous_sharma_ji_clarifies_and_resolves(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "fake-key")
    monkeypatch.setattr(
        LLMClient,
        "generate",
        lambda self, prompt, **kw: LLMResponse(
            ok=True,
            provider="groq",
            status="ready",
            text='{"intent":"order","customer_name":"Sharma ji","items":[{"item_name":"chawal","quantity":3,"unit":"kg"}],"payment_amount":0,"udhaar_amount":0,"is_udhaar":true}',
        ),
    )

    with TestClient(create_app()) as client:
        r1 = client.post(
            "/api/message",
            json={
                "text": "Sharma ji bol raha hoon, do kilo chawal nahi teen kilo chawal bhej do",
                "channel": "customer",
                "input_type": "voice",
            },
        )
        assert r1.status_code == 200
        b1 = r1.json()
        assert b1["needs_clarification"] is True
        assert b1["order"]["status"] == "pending_clarification"
        assert b1["order"]["clarification_count"] == 1
        labels = [opt["label"] for opt in b1["clarifications"][0]["options"]]
        assert any("Suresh Sharma" in lbl for lbl in labels)
        assert any("Mahesh Sharma" in lbl for lbl in labels)

        # Reply via /api/message with order_id and locality/name
        r2 = client.post(
            "/api/message",
            json={
                "text": "Sector 4 wale Suresh Sharma",
                "channel": "customer",
                "input_type": "voice",
                "order_id": b1["order"]["id"],
            },
        )
        assert r2.status_code == 200
        b2 = r2.json()
        assert b2["needs_clarification"] is False
        assert b2["order"]["status"] == "pending_approval"
        assert b2["order"]["customer_id"] == "cust_suresh_sharma"
        assert b2["order"]["subtotal"] == 225.0  # 3 * 75


def test_max_two_clarifications_then_hand_to_owner(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "fake-key")
    monkeypatch.setattr(
        LLMClient,
        "generate",
        lambda self, prompt, **kw: LLMResponse(
            ok=True,
            provider="groq",
            status="ready",
            text='{"intent":"order","customer_name":"UnknownPerson","items":[{"item_name":"mystery_item","quantity":1,"unit":null}],"payment_amount":0,"udhaar_amount":0,"is_udhaar":true}',
        ),
    )

    with TestClient(create_app()) as client:
        # Question #1 asked on creation
        r1 = client.post(
            "/api/message",
            json={"text": "xyz mangwa do", "channel": "customer", "input_type": "text"},
        )
        oid = r1.json()["order"]["id"]
        assert r1.json()["order"]["clarification_count"] == 1

        # Reply 1 still unresolved -> Question #2 asked
        r2 = client.post(
            f"/api/orders/{oid}/clarify",
            json={"answer": "still unclear", "input_type": "text"},
        )
        assert r2.status_code == 200
        assert r2.json()["needs_clarification"] is True
        assert r2.json()["order"]["clarification_count"] == 2

        # Reply 2 still unresolved -> Max 2 reached, handed to owner
        r3 = client.post(
            f"/api/orders/{oid}/clarify",
            json={"answer": "also unclear", "input_type": "text"},
        )
        assert r3.status_code == 200
        b3 = r3.json()
        assert b3["needs_clarification"] is False
        assert b3["order"]["status"] == "pending_approval"
        assert b3["order"]["clarifications"] == []
        assert any(step["status"] == "handed_to_owner" for step in b3["trace"])
