"""FastAPI application entrypoint, static mounts, and health routes."""

from __future__ import annotations

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.customers import router as customers_router
from app.config import Settings, get_settings
from app.store import get_store


def _quick_model_status(settings: Settings) -> str:
    """Return non-blocking LLM readiness status for health checks."""
    if settings.llm_provider == "none":
        return "disabled"
    if settings.llm_provider == "groq":
        return "ready" if settings.groq_api_key else "key not set"
    if settings.llm_provider == "gemini":
        return "ready" if settings.gemini_api_key else "key not set"
    if settings.llm_provider == "ollama":
        try:
            resp = httpx.get(f"{settings.ollama_url}/api/tags", timeout=0.15)
            if resp.status_code == 200:
                models = [m.get("name", "") for m in resp.json().get("models", [])]
                if any(settings.ollama_model in name for name in models):
                    return "ready"
        except Exception:
            pass
        return "model loading"
    return "unknown"


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    get_store().ensure_initialized()
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title="DukaanHisaab",
        description="Voice-first, type-friendly order and udhaar ledger assistant for kirana shops.",
        version="0.1.0",
        lifespan=_lifespan,
    )

    if settings.web_dir.is_dir():
        app.mount("/static", StaticFiles(directory=str(settings.web_dir)), name="static")

    app.include_router(customers_router)

    @app.get("/health")
    def health() -> dict[str, object]:
        current = get_settings()
        return {
            "status": "ok",
            "app": "DukaanHisaab",
            "port": current.port,
            "llm_provider": current.llm_provider,
            "model_status": _quick_model_status(current),
            "keys": current.key_status(),
        }

    @app.get("/")
    def index() -> FileResponse:
        index_file = get_settings().web_dir / "index.html"
        if not index_file.is_file():
            raise HTTPException(status_code=404, detail="Main screen not found")
        return FileResponse(index_file)

    return app


app = create_app()
