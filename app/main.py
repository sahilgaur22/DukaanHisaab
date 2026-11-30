"""FastAPI application entrypoint, static mounts, and health routes."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.customers import router as customers_router
from app.config import get_settings
from app.pipeline.llm import LLMClient
from app.store import get_store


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
        llm_status = LLMClient(current).status()
        return {
            "status": "ok",
            "app": "DukaanHisaab",
            "port": current.port,
            "llm_provider": llm_status["provider"],
            "llm_model": llm_status["model"],
            "model_status": llm_status["status"],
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
