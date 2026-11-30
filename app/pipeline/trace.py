"""Agent trace recorder for pipeline observability."""

from __future__ import annotations

from app.models import TraceStep, utc_now_iso


class TraceRecorder:
    """Collects ordered TraceStep records for each processed message."""

    def __init__(self, initial: list[TraceStep] | None = None) -> None:
        self.steps: list[TraceStep] = list(initial or [])

    def add(self, step: str, status: str, detail: str) -> None:
        self.steps.append(
            TraceStep(
                step=step,
                status=status,
                detail=detail,
                timestamp=utc_now_iso(),
            )
        )
