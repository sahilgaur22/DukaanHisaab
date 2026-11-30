"""Tests for lazy-loaded Whisper transcription endpoints and non-blocking startup."""

import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import create_app
from app.pipeline import stt
from app.pipeline.llm import LLMClient, LLMResponse


def test_app_starts_without_loading_whisper(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(stt, "_STT_INSTANCE", None)
    assert "faster_whisper" not in sys.modules

    with TestClient(create_app()) as client:
        health = client.get("/health").json()
        assert health["status"] == "ok"
        assert health["whisper_status"] in {"not_loaded", "unavailable"}

        status = client.get("/api/voice/status").json()
        assert status["loaded"] is False
        assert "faster_whisper" not in sys.modules


def test_transcribe_lazy_loads_and_routes_voice_order(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "fake-key")
    monkeypatch.setattr(stt, "_STT_INSTANCE", None)

    class FakeModel:
        def transcribe(self, path: str, **kwargs):
            assert Path(path).is_file()
            return [SimpleNamespace(text="2 kilo aata aur ek tel bhej dena")], SimpleNamespace(language="hi")

    transcriber = stt.WhisperTranscriber(model_name="tiny")
    monkeypatch.setattr(transcriber, "is_package_installed", lambda: True)
    monkeypatch.setattr(transcriber, "_load_model", lambda: FakeModel())
    monkeypatch.setattr(stt, "_STT_INSTANCE", transcriber)
    monkeypatch.setattr(
        LLMClient,
        "generate",
        lambda self, prompt, **kw: LLMResponse(
            ok=True,
            provider="groq",
            status="ready",
            text='{"intent":"order","customer_name":"Kavita","items":[{"item_name":"aata","quantity":2,"unit":"kg"},{"item_name":"tel","quantity":1,"unit":null}],"payment_amount":0,"udhaar_amount":0,"is_udhaar":false}',
        ),
    )

    with TestClient(create_app()) as client:
        # Empty upload returns 400
        empty = client.post("/api/voice/transcribe", files={"file": ("empty.webm", b"", "audio/webm")})
        assert empty.status_code == 400

        # Valid audio upload transcribes cleanly
        res = client.post(
            "/api/voice/transcribe",
            files={"file": ("note.webm", b"fake-audio-bytes", "audio/webm")},
            data={"language": "hi"},
        )
        assert res.status_code == 200
        assert res.json()["text"] == "2 kilo aata aur ek tel bhej dena"

        # Voice order endpoint transcribes + runs orchestrator
        order_res = client.post(
            "/api/voice/order",
            files={"file": ("note.webm", b"fake-audio-bytes", "audio/webm")},
            data={"channel": "customer", "customer_id": "cust_kavita"},
        )
        assert order_res.status_code == 200
        body = order_res.json()
        assert body["transcript"] == "2 kilo aata aur ek tel bhej dena"
        assert body["response"]["order"]["source"] == "customer_voice"
        assert body["response"]["order"]["subtotal"] == 249.0
