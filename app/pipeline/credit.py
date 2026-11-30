"""Code-enforced credit limit and overdue checks (never refuses credit)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.models import Customer


@dataclass(frozen=True)
class CreditCheckResult:
    is_overdue: bool
    days_overdue: int
    over_limit: bool
    projected_balance: float
    warning: str | None


def compute_days_overdue(customer: Customer, reference_date: date | None = None) -> int:
    """Return days past customer's due_date when balance > 0, else 0."""
    if customer.balance <= 0 or not customer.due_date:
        return 0
    try:
        due = date.fromisoformat(customer.due_date)
    except ValueError:
        return 0
    today = reference_date or date.today()
    return max(0, (today - due).days)


def check_customer_credit(
    customer: Customer | None,
    new_udhaar: float = 0.0,
    reference_date: date | None = None,
) -> CreditCheckResult:
    """Check overdue status and credit limit without ever blocking the order."""
    if customer is None:
        return CreditCheckResult(
            is_overdue=False,
            days_overdue=0,
            over_limit=False,
            projected_balance=max(0.0, round(new_udhaar, 2)),
            warning=None,
        )

    days_overdue = compute_days_overdue(customer, reference_date=reference_date)
    is_overdue = days_overdue > 0
    projected = round(customer.balance + max(0.0, new_udhaar), 2)
    over_limit = customer.credit_limit > 0 and projected > customer.credit_limit

    parts: list[str] = []
    if is_overdue:
        parts.append(
            f"{customer.name} is {days_overdue} days overdue (Rs {customer.balance:.0f} pending)"
        )
    if over_limit:
        parts.append(
            f"Projected balance Rs {projected:.0f} exceeds limit Rs {customer.credit_limit:.0f}"
        )

    return CreditCheckResult(
        is_overdue=is_overdue,
        days_overdue=days_overdue,
        over_limit=over_limit,
        projected_balance=projected,
        warning="; ".join(parts) if parts else None,
    )
