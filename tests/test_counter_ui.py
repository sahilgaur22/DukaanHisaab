"""Tests for reusable input bar, voice controller, and counter mode assets."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def test_counter_and_input_bar_files_served(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    with TestClient(create_app()) as client:
        for asset in (
            "/static/js/voice.js",
            "/static/js/input_bar.js",
            "/static/js/views/counter.js",
        ):
            res = client.get(asset)
            assert res.status_code == 200, f"Missing {asset}"


def test_input_bar_accessibility_and_equal_mic_text_rules() -> None:
    input_bar = (WEB_DIR / "js" / "input_bar.js").read_text(encoding="utf-8")
    voice_js = (WEB_DIR / "js" / "voice.js").read_text(encoding="utf-8")
    app_css = (WEB_DIR / "css" / "app.css").read_text(encoding="utf-8")

    assert 'aria-live="polite"' in input_bar
    assert 'aria-pressed="false"' in input_bar
    assert "e.key === \"Enter\" && !e.shiftKey" in input_bar
    assert "webkitSpeechRecognition" in voice_js

    assert "min-height: 56px" in app_css
    assert "height: 56px" in app_css
    assert "width: 48px" in app_css
    assert "prefers-reduced-motion" in (WEB_DIR / "css" / "tokens.css").read_text(encoding="utf-8")
    assert "#000000" not in app_css.lower()
