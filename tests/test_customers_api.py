"""API tests for customers, price list, and sample notes endpoints."""

from pathlib import Path
from fastapi.testclient import TestClient

from app.main import create_app


def _client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    return TestClient(create_app())


def test_list_and_search_customers(tmp_path: Path, monkeypatch) -> None:
    with _client(tmp_path, monkeypatch) as client:
        res = client.get("/api/customers")
        assert res.status_code == 200
        assert len(res.json()) == 8

        sharmas = client.get("/api/customers?q=sharma").json()
        assert len(sharmas) == 2


def test_create_get_and_patch_customer(tmp_path: Path, monkeypatch) -> None:
    with _client(tmp_path, monkeypatch) as client:
        created = client.post(
            "/api/customers",
            json={"name": "Deepak Joshi", "phone": "9800000199", "locality": "Civil Lines"},
        )
        assert created.status_code == 201
        cid = created.json()["id"]

        patched = client.patch(f"/api/customers/{cid}", json={"reminder_mode": "auto"})
        assert patched.status_code == 200
        assert patched.json()["reminder_mode"] == "auto"

        detail = client.get(f"/api/customers/{cid}")
        assert detail.status_code == 200
        assert detail.json()["customer"]["name"] == "Deepak Joshi"

        missing = client.get("/api/customers/does_not_exist")
        assert missing.status_code == 404


def test_price_list_and_samples(tmp_path: Path, monkeypatch) -> None:
    with _client(tmp_path, monkeypatch) as client:
        all_items = client.get("/api/price-list").json()
        assert len(all_items) == 25

        aata = client.get("/api/price-list?q=ata").json()
        assert any(item["id"] == "item_aata" for item in aata)

        dairy = client.get("/api/price-list?category=dairy").json()
        assert len(dairy) >= 3

        samples = client.get("/api/samples").json()
        assert len(samples) == 4
