"""Application configuration loaded from environment variables with safe defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: str | None, default: int) -> int:
    if value is None or not value.strip():
        return default
    try:
        return int(value.strip())
    except ValueError:
        return default


def _load_dotenv_if_present(env_path: Path) -> None:
    """Populate os.environ from a local .env file if it exists, without overriding."""
    if not env_path.is_file():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except OSError:
        pass


@dataclass(frozen=True)
class Settings:
    """Runtime settings with keyless startup defaults."""

    port: int
    data_dir: Path
    web_dir: Path
    seed_dir: Path
    llm_provider: str
    ollama_url: str
    ollama_model: str
    groq_api_key: str
    groq_model: str
    gemini_api_key: str
    gemini_model: str
    whisper_model: str
    auto_send_enabled: bool
    sender: str
    telegram_bot_token: str
    telegram_chat_id: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_pass: str
    smtp_from: str

    def key_status(self) -> dict[str, str]:
        """Return safe status labels for optional external keys."""
        smtp_configured = bool(self.smtp_host and self.smtp_user and self.smtp_pass)
        return {
            "groq": "configured" if self.groq_api_key else "key not set",
            "gemini": "configured" if self.gemini_api_key else "key not set",
            "telegram": "configured" if self.telegram_bot_token else "key not set",
            "smtp": "configured" if smtp_configured else "key not set",
        }


def get_settings() -> Settings:
    """Read current environment settings safely with no required .env or API keys."""
    _load_dotenv_if_present(BASE_DIR / ".env")
    data_dir_raw = os.getenv("DATA_DIR", "").strip() or str(BASE_DIR / "data")
    return Settings(
        port=_parse_int(os.getenv("PORT"), 3000),
        data_dir=Path(data_dir_raw),
        web_dir=BASE_DIR / "web",
        seed_dir=BASE_DIR / "seed",
        llm_provider=(os.getenv("LLM_PROVIDER") or "ollama").strip().lower(),
        ollama_url=(os.getenv("OLLAMA_URL") or "http://localhost:11434").strip().rstrip("/"),
        ollama_model=(os.getenv("OLLAMA_MODEL") or "qwen2.5:3b").strip(),
        groq_api_key=(os.getenv("GROQ_API_KEY") or "").strip(),
        groq_model=(os.getenv("GROQ_MODEL") or "llama-3.3-70b-versatile").strip(),
        gemini_api_key=(os.getenv("GEMINI_API_KEY") or "").strip(),
        gemini_model=(os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip(),
        whisper_model=(os.getenv("WHISPER_MODEL") or "tiny").strip(),
        auto_send_enabled=_parse_bool(os.getenv("AUTO_SEND_ENABLED"), False),
        sender=(os.getenv("SENDER") or "none").strip().lower(),
        telegram_bot_token=(os.getenv("TELEGRAM_BOT_TOKEN") or "").strip(),
        telegram_chat_id=(os.getenv("TELEGRAM_CHAT_ID") or "").strip(),
        smtp_host=(os.getenv("SMTP_HOST") or "").strip(),
        smtp_port=_parse_int(os.getenv("SMTP_PORT"), 587),
        smtp_user=(os.getenv("SMTP_USER") or "").strip(),
        smtp_pass=(os.getenv("SMTP_PASS") or "").strip(),
        smtp_from=(os.getenv("SMTP_FROM") or "").strip(),
    )
