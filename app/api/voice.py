"""Voice transcription endpoints (lazy-loaded faster-whisper fallback)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.models import ChannelType, MessageRequest
from app.pipeline.orchestrator import process_message
from app.pipeline.stt import get_stt

router = APIRouter(prefix="/api/voice", tags=["voice"])


@router.get("/status")
def voice_status() -> dict[str, Any]:
    """Return Whisper readiness without triggering model loading."""
    return get_stt().status()


@router.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language: str | None = Form(default=None),
) -> dict[str, Any]:
    """Transcribe an uploaded audio note via lazy-loaded faster-whisper."""
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty")

    suffix = Path(file.filename or "audio.webm").suffix or ".webm"
    result = get_stt().transcribe_bytes(audio_bytes, suffix=suffix, language=language)
    if not result.ok:
        raise HTTPException(status_code=503, detail=result.error or "Transcription unavailable")

    return {
        "ok": True,
        "text": result.text,
        "language": result.language,
        "model": result.model,
        "status": result.status,
    }


@router.post("/order")
async def transcribe_and_process_order(
    file: UploadFile = File(...),
    channel: ChannelType = Form(default="customer"),
    customer_id: str | None = Form(default=None),
    order_id: str | None = Form(default=None),
    language: str | None = Form(default=None),
) -> dict[str, Any]:
    """Transcribe an audio upload and route it through /api/message pipeline."""
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty")

    suffix = Path(file.filename or "audio.webm").suffix or ".webm"
    stt_res = get_stt().transcribe_bytes(audio_bytes, suffix=suffix, language=language)
    if not stt_res.ok:
        raise HTTPException(status_code=503, detail=stt_res.error or "Transcription unavailable")
    if not stt_res.text.strip():
        raise HTTPException(status_code=422, detail="Could not hear speech in audio; please type or try again")

    msg_res = process_message(
        MessageRequest(
            text=stt_res.text,
            channel=channel,
            input_type="voice",
            customer_id=customer_id,
            order_id=order_id,
        )
    )
    return {
        "transcript": stt_res.text,
        "language": stt_res.language,
        "response": msg_res.model_dump(),
    }
