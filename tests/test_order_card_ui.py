"""Tests for reusable order card, Pending Approvals view, and voice/typed approval phrases."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def test_order_card_and_approvals_assets_served(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    with TestClient(create_app()) as client:
        for asset in (
            "/static/js/views/order_card.js",
            "/static/js/views/approvals.js",
        ):
            assert client.get(asset).status_code == 200


def test_order_card_supports_tap_edit_and_voice_phrases() -> None:
    card_js = (WEB_DIR / "js" / "views" / "order_card.js").read_text(encoding="utf-8")
    approvals_js = (WEB_DIR / "js" / "views" / "approvals.js").read_text(encoding="utf-8")

    assert "detectApprovalCommand" in card_js
    assert '"haan"' in card_js
    assert '"हाँ"' in card_js
    assert "data-order-approve" in card_js
    assert "data-order-edit" in card_js
    assert "data-order-reject" in card_js
    assert "tabular-nums" in card_js
    assert "renderOrderCard" in approvals_js

    for txt in (card_js, approvals_js):
        assert "#000000" not in txt.lower()
        assert "http://" not in txt.lower() and "https://" not in txt.lower()
