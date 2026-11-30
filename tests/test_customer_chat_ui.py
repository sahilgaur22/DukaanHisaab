"""Tests for /customer chat page and owner inbox view."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def test_customer_chat_page_and_assets_served(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    with TestClient(create_app()) as client:
        res = client.get("/customer")
        assert res.status_code == 200
        assert "Simulated WhatsApp" in res.text
        assert "/static/js/customer_chat.js" in res.text
        assert "/static/css/customer.css" in res.text

        for asset in (
            "/static/js/customer_chat.js",
            "/static/js/views/inbox.js",
            "/static/css/customer.css",
        ):
            assert client.get(asset).status_code == 200


def test_customer_chat_bubbles_and_offline_compliance() -> None:
    cust_css = (WEB_DIR / "css" / "customer.css").read_text(encoding="utf-8")
    cust_js = (WEB_DIR / "js" / "customer_chat.js").read_text(encoding="utf-8")
    inbox_js = (WEB_DIR / "js" / "views" / "inbox.js").read_text(encoding="utf-8")

    assert "var(--divider)" in cust_css
    assert "border-radius: 16px 16px 4px 16px" in cust_css
    assert "min-height: 48px" in cust_css
    assert "/api/voice/order" in cust_js
    assert "mountInputBar" in cust_js
    assert "simulated_whatsapp" in inbox_js

    for txt in (cust_css, cust_js, inbox_js):
        assert "#000000" not in txt.lower()
        assert "http://" not in txt.lower() and "https://" not in txt.lower()
