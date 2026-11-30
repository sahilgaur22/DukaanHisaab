"""Lazy-loaded faster-whisper speech-to-text helper (never blocks app startup)."""

from __future__ import annotations

import importlib.util
import os
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config import get_settings


@dataclass(frozen=True)
class TranscriptionResult:
    ok: bool
    text: str = ""
    language: str = ""
    status: str = "not_loaded"
    model: str = "tiny"
    error: str | None = None


class WhisperTranscriber:
    """Thread-safe lazy loader for faster-whisper."""

    def __init__(self, model_name: str | None = None) -> None:
        self._model_name = model_name
        self._model: Any = None
        self._state: str = "not_loaded"
        self._last_error: str | None = None
        self._lock = threading.Lock()

    @property
    def model_name(self) -> str:
        return self._model_name or get_settings().whisper_model

    def is_package_installed(self) -> bool:
        return importlib.util.find_spec("faster_whisper") is not None

    def status(self) -> dict[str, Any]:
        installed = self.is_package_installed()
        current_state = self._state if installed else "unavailable"
        return {
            "status": current_state,
            "model": self.model_name,
            "installed": installed,
            "loaded": self._model is not None,
            "error": self._last_error,
        }

    def _load_model(self) -> Any:
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            self._state = "model loading"
            try:
                from faster_whisper import WhisperModel  # lazy import so startup stays fast

                self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
                self._state = "ready"
                self._last_error = None
                return self._model
            except Exception as exc:
                self._state = "unavailable"
                self._last_error = str(exc)
                raise

    def transcribe_bytes(
        self,
        audio_bytes: bytes,
        *,
        suffix: str = ".webm",
        language: str | None = None,
    ) -> TranscriptionResult:
        """Transcribe uploaded audio bytes using lazy-loaded Whisper."""
        if not audio_bytes:
            return TranscriptionResult(
                ok=False,
                status=self._state,
                model=self.model_name,
                error="Empty audio file",
            )
        if not self.is_package_installed():
            return TranscriptionResult(
                ok=False,
                status="unavailable",
                model=self.model_name,
                error="faster-whisper is not installed; use browser mic or typed input",
            )

        tmp_path: Path | None = None
        try:
            model = self._load_model()
            safe_suffix = suffix if suffix.startswith(".") else f".{suffix}"
            with tempfile.NamedTemporaryFile(delete=False, suffix=safe_suffix) as tmp:
                tmp.write(audio_bytes)
                tmp_path = Path(tmp.name)

            segments, info = model.transcribe(
                str(tmp_path),
                language=language or None,
                vad_filter=True,
            )
            text = " ".join(seg.text.strip() for seg in segments if getattr(seg, "text", "").strip()).strip()
            detected_lang = getattr(info, "language", "") or (language or "")
            return TranscriptionResult(
                ok=True,
                text=text,
                language=detected_lang,
                status="ready",
                model=self.model_name,
            )
        except Exception as exc:
            return TranscriptionResult(
                ok=False,
                status="unavailable",
                model=self.model_name,
                error=str(exc),
            )
        finally:
            if tmp_path is not None and tmp_path.exists():
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass


_STT_LOCK = threading.Lock()
_STT_INSTANCE: WhisperTranscriber | None = None


def get_stt() -> WhisperTranscriber:
    global _STT_INSTANCE
    with _STT_LOCK:
        if _STT_INSTANCE is None:
            _STT_INSTANCE = WhisperTranscriber()
        return _STT_INSTANCE
