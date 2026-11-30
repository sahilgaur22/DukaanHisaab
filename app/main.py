"""FastAPI application entrypoint, static mounts, and health routes."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title="DukaanHisaab",
        description="Voice-first, type-friendly order and udhaar ledger assistant for kirana shops.",
        version="0.1.0",
    )

    if settings.web_dir.is_dir():
        app.mount("/static", StaticFiles(directory=str(settings.web_dir)), name="static")

    @app.get("/health")
    def health() -> dict[str, object]:
        current = get_settings()
        return {
            "status": "ok",
            "app": "DukaanHisaab",
            "llm_provider": current.llm_provider,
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
