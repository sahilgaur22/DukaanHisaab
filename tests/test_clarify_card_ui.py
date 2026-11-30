"""Tests for clarification cards UI (tap chips, voice, and typed reply)."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def test_clarify_card_served_and_uses_input_bar(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    with TestClient(create_app()) as client:
        res = client.get("/static/js/views/clarify_card.js")
        assert res.status_code == 200

    clarify_js = (WEB_DIR / "js" / "views" / "clarify_card.js").read_text(encoding="utf-8")
    order_card_js = (WEB_DIR / "js" / "views" / "order_card.js").read_text(encoding="utf-8")
    assert "mountInputBar" in clarify_js
    assert "quick-chip" in clarify_js
    assert "renderClarifySection" in order_card_js
    assert "#000000" not in clarify_js.lower()
    assert "http://" not in clarify_js.lower() and "https://" not in clarify_js.lower()
