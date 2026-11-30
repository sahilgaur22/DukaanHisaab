"""Tests for order approval, rejection, packing status, inbox, and ledger reconciliation."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.pipeline.llm import LLMClient, LLMResponse


def test_approve_mixed_payment_and_udhaar_updates_ledger_and_balance(tmp_path: Path, monkeypatch) -> None:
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
            text='{"intent":"order_and_payment","customer_name":"Ramesh","items":[],"payment_amount":200,"udhaar_amount":300,"is_udhaar":true}',
        ),
    )

    with TestClient(create_app()) as client:
        msg_res = client.post(
            "/api/message",
            json={
                "text": "Ramesh ne 200 diye aur 300 ka saman udhaar",
                "channel": "counter",
                "input_type": "voice",
            },
        )
        order_id = msg_res.json()["order"]["id"]

        # Before approval, Ramesh's balance is unchanged (450)
        cust_before = client.get("/api/customers/cust_ramesh").json()["customer"]
        assert cust_before["balance"] == 450.0

        # Approve order
        app_res = client.post(
            f"/api/orders/{order_id}/approve",
            json={"approved_by_voice": True},
        )
        assert app_res.status_code == 200
        body = app_res.json()
        assert body["order"]["status"] == "approved"
        # 450 - 200 + 300 = 550
        assert body["customer"]["balance"] == 550.0
        assert "Order confirmed" in body["confirmation_draft"]["en"]

        # Re-approving returns 409
        dup = client.post(f"/api/orders/{order_id}/approve")
        assert dup.status_code == 409

        # Ledger reconciles with new balance
        ledger = client.get("/api/ledger?customer_id=cust_ramesh").json()
        net = sum(e["amount"] if e["entry_type"] == "udhaar" else (-e["amount"] if e["entry_type"] == "payment" else 0) for e in ledger)
        assert net == 550.0


def test_customer_inbox_reject_and_packing_flow(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "fake-key")

    outputs = [
        '{"intent":"order","customer_name":"Kavita","items":[{"item_name":"aata","quantity":2,"unit":"kg"}],"payment_amount":0,"udhaar_amount":0,"is_udhaar":false}',
        '{"intent":"order","customer_name":"Meena","items":[{"item_name":"poha","quantity":1,"unit":"kg"}],"payment_amount":0,"udhaar_amount":0,"is_udhaar":true}',
    ]
    monkeypatch.setattr(
        LLMClient,
        "generate",
        lambda self, prompt, **kw: LLMResponse(ok=True, provider="groq", status="ready", text=outputs.pop(0)),
    )

    with TestClient(create_app()) as client:
        o1 = client.post(
            "/api/message",
            json={"text": "2 kilo aata", "channel": "customer", "input_type": "text", "customer_id": "cust_kavita"},
        ).json()["order"]["id"]
        o2 = client.post(
            "/api/message",
            json={"text": "1 kilo poha udhaar", "channel": "customer", "input_type": "voice", "customer_id": "cust_meena"},
        ).json()["order"]["id"]

        inbox = client.get("/api/inbox").json()
        assert inbox["label"] == "Simulated WhatsApp"
        assert inbox["pending_count"] == 2

        # Approve o1 and advance packing
        assert client.post(f"/api/orders/{o1}/approve").status_code == 200
        pack = client.patch(f"/api/orders/{o1}/packing", json={"status": "done"})
        assert pack.status_code == 200
        assert pack.json()["status"] == "done"

        # Reject o2 -> Meena balance stays 210
        rej = client.post(f"/api/orders/{o2}/reject")
        assert rej.status_code == 200
        assert rej.json()["status"] == "rejected"
        assert client.get("/api/customers/cust_meena").json()["customer"]["balance"] == 210.0
