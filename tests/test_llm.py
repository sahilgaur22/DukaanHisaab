"""Tests for LLM client abstraction: hosted-first priority, Ollama fallback, and missing keys."""

import httpx

from app.config import get_settings
from app.pipeline.llm import LLMClient


def test_llm_missing_keys_never_crash(monkeypatch) -> None:
    monkeypatch.setattr(httpx, "get", lambda *a, **kw: (_ for _ in ()).throw(httpx.ConnectError("down")))
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: (_ for _ in ()).throw(httpx.ConnectError("down")))

    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    groq_client = LLMClient(get_settings())
    assert groq_client.status()["status"] == "key not set"
    res = groq_client.generate("hello", json_mode=True)
    assert res.ok is False
    assert res.status == "key not set"

    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    gemini_client = LLMClient(get_settings())
    assert gemini_client.status()["status"] == "key not set"
    res2 = gemini_client.generate("hello", json_mode=True)
    assert res2.ok is False
    assert res2.status == "key not set"

    monkeypatch.setenv("LLM_PROVIDER", "none")
    none_client = LLMClient(get_settings())
    assert none_client.status()["status"] == "disabled"
    assert none_client.generate("hello").ok is False


def test_hosted_llm_takes_priority_over_ollama_then_falls_back(monkeypatch) -> None:
    class FakeResp:
        def __init__(self, payload: dict) -> None:
            self.status_code = 200
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return self._payload

    monkeypatch.setenv("LLM_PROVIDER", "auto")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")

    # Even if Ollama is also running, hosted Groq wins first
    monkeypatch.setattr(
        httpx,
        "get",
        lambda *a, **kw: FakeResp({"models": [{"name": "qwen2.5:3b"}]}),
    )
    called_urls: list[str] = []

    def fake_post(url, *args, **kwargs):
        called_urls.append(url)
        return FakeResp({"choices": [{"message": {"content": '{"intent":"order"}'}}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LLMClient(get_settings())
    assert client.status()["provider"] == "groq"
    res = client.generate("2 kilo aata", json_mode=True)
    assert res.ok is True
    assert res.provider == "groq"
    assert "api.groq.com" in called_urls[0]

    # If hosted Groq fails, automatically fall back to local Ollama
    def fake_post_fallback(url, *args, **kwargs):
        if "api.groq.com" in url:
            raise httpx.ConnectError("groq unavailable")
        return FakeResp({"message": {"content": '{"intent":"order"}'}})

    monkeypatch.setattr(httpx, "post", fake_post_fallback)
    res_fb = client.generate("2 kilo aata", json_mode=True)
    assert res_fb.ok is True
    assert res_fb.provider == "ollama"


def test_auto_uses_ollama_when_no_api_keys_set(monkeypatch) -> None:
    class FakeResp:
        def __init__(self, payload: dict) -> None:
            self.status_code = 200
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return self._payload

    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    monkeypatch.setattr(
        httpx,
        "get",
        lambda *a, **kw: FakeResp({"models": [{"name": "llama3.2:3b"}]}),
    )
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *a, **kw: FakeResp({"message": {"content": '{"intent":"payment"}'}}),
    )

    client = LLMClient(get_settings())
    st = client.status()
    assert st["provider"] == "ollama"
    assert st["model"] == "llama3.2:3b"
    assert st["status"] == "ready"
    res = client.generate("Ramesh ne 200 diye", json_mode=True)
    assert res.ok is True
    assert res.provider == "ollama"
