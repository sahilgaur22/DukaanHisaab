"""Tests for spoken reply logic via speechSynthesis gated by should_speak."""

from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def test_speech_synthesis_reply_rules() -> None:
    voice_js = (WEB_DIR / "js" / "voice.js").read_text(encoding="utf-8")
    app_js = (WEB_DIR / "js" / "app.js").read_text(encoding="utf-8")
    chat_js = (WEB_DIR / "js" / "customer_chat.js").read_text(encoding="utf-8")

    assert "export function speakReply" in voice_js
    assert "window.speechSynthesis" in voice_js
    assert 'lang === "hi" ? "hi-IN" : "en-IN"' in voice_js

    assert "res.should_speak" in app_js
    assert "speakReply(" in app_js
    assert "res.should_speak" in chat_js
    assert "speakReply(" in chat_js
