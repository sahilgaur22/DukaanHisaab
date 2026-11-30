"""LLM client abstraction: hosted LLM (Groq/Gemini) priority first, then local Ollama fallback."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from app.config import Settings, get_settings


@dataclass(frozen=True)
class LLMResponse:
    ok: bool
    text: str = ""
    provider: str = "none"
    model: str = ""
    status: str = "disabled"
    error: str | None = None


class LLMClient:
    """Unified chat completion client prioritizing hosted API keys first, then local Ollama."""

    def __init__(self, settings: Settings | None = None, timeout: float = 12.0) -> None:
        self.settings = settings or get_settings()
        self.timeout = timeout

    def _provider_order(self) -> list[str]:
        pref = self.settings.llm_provider
        if pref == "none":
            return []
        if pref == "gemini":
            return ["gemini", "groq", "ollama"]
        if pref == "ollama":
            return ["ollama", "groq", "gemini"]
        # Default ("auto", "groq", or unknown): hosted LLMs first, local Ollama next
        return ["groq", "gemini", "ollama"]

    def _probe_ollama_model(self) -> str | None:
        """Return configured Ollama model if available, or first pulled model if reachable."""
        try:
            resp = httpx.get(f"{self.settings.ollama_url}/api/tags", timeout=0.25)
            if resp.status_code != 200:
                return None
            models = [m.get("name", "") for m in resp.json().get("models", []) if m.get("name")]
            if not models:
                return None
            for name in models:
                if self.settings.ollama_model in name:
                    return name
            return models[0]
        except Exception:
            return None

    def status(self) -> dict[str, str]:
        """Return non-blocking readiness status following hosted-first, Ollama-second priority."""
        pref = self.settings.llm_provider
        if pref == "none":
            return {"provider": "none", "model": "", "status": "disabled"}

        for provider in self._provider_order():
            if provider == "groq" and self.settings.groq_api_key:
                return {"provider": "groq", "model": self.settings.groq_model, "status": "ready"}
            if provider == "gemini" and self.settings.gemini_api_key:
                return {"provider": "gemini", "model": self.settings.gemini_model, "status": "ready"}
            if provider == "ollama":
                found_model = self._probe_ollama_model()
                if found_model:
                    return {"provider": "ollama", "model": found_model, "status": "ready"}

        if pref == "groq" and not self.settings.groq_api_key:
            return {"provider": "groq", "model": self.settings.groq_model, "status": "key not set"}
        if pref == "gemini" and not self.settings.gemini_api_key:
            return {"provider": "gemini", "model": self.settings.gemini_model, "status": "key not set"}
        return {"provider": "ollama", "model": self.settings.ollama_model, "status": "model loading"}

    def generate(
        self,
        prompt: str,
        *,
        system: str = "",
        json_mode: bool = False,
        temperature: float = 0.1,
    ) -> LLMResponse:
        """Try providers in priority order (hosted LLM first, then Ollama) without crashing."""
        pref = self.settings.llm_provider
        if pref == "none":
            return LLMResponse(ok=False, provider="none", status="disabled", error="LLM disabled")

        last_failure: LLMResponse | None = None
        for provider in self._provider_order():
            if provider == "groq":
                if not self.settings.groq_api_key:
                    if pref == "groq" and last_failure is None:
                        last_failure = LLMResponse(
                            ok=False,
                            provider="groq",
                            model=self.settings.groq_model,
                            status="key not set",
                            error="GROQ_API_KEY is key not set",
                        )
                    continue
                res = self._call_groq(prompt, system=system, json_mode=json_mode, temperature=temperature)
            elif provider == "gemini":
                if not self.settings.gemini_api_key:
                    if pref == "gemini" and last_failure is None:
                        last_failure = LLMResponse(
                            ok=False,
                            provider="gemini",
                            model=self.settings.gemini_model,
                            status="key not set",
                            error="GEMINI_API_KEY is key not set",
                        )
                    continue
                res = self._call_gemini(prompt, system=system, json_mode=json_mode, temperature=temperature)
            else:
                res = self._call_ollama(prompt, system=system, json_mode=json_mode, temperature=temperature)

            if res.ok:
                return res
            if last_failure is None or pref == provider:
                last_failure = res

        return last_failure or LLMResponse(
            ok=False,
            provider="ollama",
            model=self.settings.ollama_model,
            status="model loading",
            error="No LLM provider available",
        )

    def _call_ollama(
        self, prompt: str, *, system: str, json_mode: bool, temperature: float
    ) -> LLMResponse:
        model = self._probe_ollama_model() or self.settings.ollama_model
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        if json_mode:
            payload["format"] = "json"

        try:
            resp = httpx.post(
                f"{self.settings.ollama_url}/api/chat",
                json=payload,
                timeout=self.timeout,
            )
            if resp.status_code == 404:
                return LLMResponse(
                    ok=False,
                    provider="ollama",
                    model=model,
                    status="model loading",
                    error="Ollama model not ready yet",
                )
            resp.raise_for_status()
            data = resp.json()
            text = (data.get("message") or {}).get("content", "")
            return LLMResponse(ok=True, text=text, provider="ollama", model=model, status="ready")
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            return LLMResponse(
                ok=False,
                provider="ollama",
                model=model,
                status="model loading",
                error=str(exc),
            )
        except Exception as exc:
            return LLMResponse(
                ok=False, provider="ollama", model=model, status="error", error=str(exc)
            )

    def _call_groq(
        self, prompt: str, *, system: str, json_mode: bool, temperature: float
    ) -> LLMResponse:
        model = self.settings.groq_model
        if not self.settings.groq_api_key:
            return LLMResponse(
                ok=False,
                provider="groq",
                model=model,
                status="key not set",
                error="GROQ_API_KEY is key not set",
            )

        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        try:
            resp = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return LLMResponse(ok=True, text=text, provider="groq", model=model, status="ready")
        except Exception as exc:
            return LLMResponse(
                ok=False, provider="groq", model=model, status="error", error=str(exc)
            )

    def _call_gemini(
        self, prompt: str, *, system: str, json_mode: bool, temperature: float
    ) -> LLMResponse:
        model = self.settings.gemini_model
        if not self.settings.gemini_api_key:
            return LLMResponse(
                ok=False,
                provider="gemini",
                model=model,
                status="key not set",
                error="GEMINI_API_KEY is key not set",
            )

        gen_cfg: dict[str, Any] = {"temperature": temperature}
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg,
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={self.settings.gemini_api_key}"
        )
        try:
            resp = httpx.post(url, json=payload, timeout=self.timeout)
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return LLMResponse(ok=True, text=text, provider="gemini", model=model, status="ready")
        except Exception as exc:
            return LLMResponse(
                ok=False, provider="gemini", model=model, status="error", error=str(exc)
            )
