"""Smoke tests for health and root routes."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["app"] == "DukaanHisaab"
    assert payload["model_status"] in {"model loading", "ready", "key not set", "disabled"}
    assert payload["keys"]["groq"] == "key not set"
    assert payload["keys"]["gemini"] == "key not set"


def test_root_returns_main_screen() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "DukaanHisaab" in response.text
    assert "Bolo ya likho, hisaab ho gaya." in response.text
