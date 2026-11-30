"""FastAPI application entrypoint, static mounts, and health routes."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.customers import router as customers_router
from app.api.inbox import router as inbox_router
from app.api.message import router as message_router
from app.api.orders import router as orders_router
from app.api.settings import router as settings_router
from app.api.voice import router as voice_router
from app.config import get_settings
from app.pipeline.llm import LLMClient
from app.pipeline.orchestrator import flush_message_queue
from app.pipeline.stt import get_stt
from app.store import get_store


async def _queue_worker_loop(stop_event: asyncio.Event) -> None:
    """Periodically drain queued messages once an LLM becomes reachable."""
    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=15.0)
            break
        except asyncio.TimeoutError:
            pass
        try:
            store = get_store()
            queued = store.read("message_queue")
            if any(row.get("status") == "queued" for row in queued):
                if LLMClient().status()["status"] == "ready":
                    await asyncio.to_thread(flush_message_queue, store=store)
        except Exception:
            pass


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    get_store().ensure_initialized()
    stop_event = asyncio.Event()
    worker = asyncio.create_task(_queue_worker_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        worker.cancel()
        try:
            await worker
        except asyncio.CancelledError:
            pass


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
    app.include_router(message_router)
    app.include_router(orders_router)
    app.include_router(inbox_router)
    app.include_router(voice_router)
    app.include_router(settings_router)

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
            "whisper_status": get_stt().status()["status"],
            "keys": current.key_status(),
        }

    @app.get("/")
    def index() -> FileResponse:
        index_file = get_settings().web_dir / "index.html"
        if not index_file.is_file():
            raise HTTPException(status_code=404, detail="Main screen not found")
        return FileResponse(index_file)

    @app.get("/customer")
    def customer_chat() -> FileResponse:
        customer_file = get_settings().web_dir / "customer.html"
        if not customer_file.is_file():
            raise HTTPException(status_code=404, detail="Customer chat not found")
        return FileResponse(customer_file)

    @app.get("/preview")
    def style_preview() -> FileResponse:
        preview_file = get_settings().web_dir / "preview.html"
        if not preview_file.is_file():
            raise HTTPException(status_code=404, detail="Style preview not found")
        return FileResponse(preview_file)

    @app.get("/favicon.ico")
    def favicon() -> FileResponse:
        icon_file = get_settings().web_dir / "assets" / "icons" / "favicon.ico"
        if not icon_file.is_file():
            raise HTTPException(status_code=404, detail="Favicon not found")
        return FileResponse(icon_file)

    @app.get("/manifest.webmanifest")
    def manifest() -> FileResponse:
        manifest_file = get_settings().web_dir / "manifest.webmanifest"
        if not manifest_file.is_file():
            raise HTTPException(status_code=404, detail="Manifest not found")
        return FileResponse(manifest_file, media_type="application/manifest+json")

    return app


app = create_app()
