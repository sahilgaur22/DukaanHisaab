"""Tests for guided-entry fallback API when no LLM is available."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_guided_entry_works_with_no_llm_and_approves(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LLM_PROVIDER", "none")

    with TestClient(create_app()) as client:
        opts = client.get("/api/guided/options")
        assert opts.status_code == 200
        assert len(opts.json()["customers"]) == 8
        assert len(opts.json()["price_list"]) == 25
        assert opts.json()["llm_status"]["status"] == "disabled"

        # Empty submission rejected
        bad = client.post("/api/orders/guided", json={})
        assert bad.status_code == 400

        # Udhaar without customer rejected
        bad_udhaar = client.post(
            "/api/orders/guided",
            json={"items": [{"item_id": "item_aata", "quantity": 2}], "is_udhaar": True},
        )
        assert bad_udhaar.status_code == 400

        # Valid guided entry for overdue customer Anil Yadav
        res = client.post(
            "/api/orders/guided",
            json={
                "customer_id": "cust_anil",
                "items": [
                    {"item_id": "item_aata", "quantity": 2},
                    {"item_id": "item_sarson_tel", "quantity": 1},
                ],
                "payment_amount": 50,
                "is_udhaar": True,
                "note": "Counter guided entry",
            },
        )
        assert res.status_code == 201
        body = res.json()
        order = body["order"]
        assert order["status"] == "pending_approval"
        assert order["subtotal"] == 249.0
        assert order["payment_received"] == 50.0
        assert order["udhaar_added"] == 199.0
        assert order["is_overdue"] is True

        # Approve guided order -> updates Anil's balance (1400 + 249 - 50 = 1599)
        app_res = client.post(f"/api/orders/{order['id']}/approve")
        assert app_res.status_code == 200
        assert app_res.json()["customer"]["balance"] == 1599.0
