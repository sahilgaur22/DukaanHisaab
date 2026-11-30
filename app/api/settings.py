"""Settings API endpoints for shop name, language, and reminder preferences."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.store import get_store

router = APIRouter(prefix="/api", tags=["settings"])


class SettingsUpdate(BaseModel):
    shop_name: str | None = Field(default=None, min_length=1, max_length=80)
    language: Literal["en", "hi"] | None = None
    always_speak: bool | None = None
    auto_pause: bool | None = None
    daily_cap: int | None = Field(default=None, ge=1, le=200)
    quiet_hours_start: int | None = Field(default=None, ge=0, le=23)
    quiet_hours_end: int | None = Field(default=None, ge=0, le=23)
    cooldown_days: int | None = Field(default=None, ge=0, le=90)
    default_reschedule_days: int | None = Field(default=None, ge=1, le=60)


@router.get("/settings")
def get_app_settings() -> dict[str, Any]:
    return get_store().read("settings")


@router.patch("/settings")
def update_app_settings(payload: SettingsUpdate) -> dict[str, Any]:
    updates = payload.model_dump(exclude_unset=True)
    if "shop_name" in updates and updates["shop_name"] is not None:
        updates["shop_name"] = updates["shop_name"].strip()
    return get_store().update("settings", lambda cur: {**cur, **updates})
