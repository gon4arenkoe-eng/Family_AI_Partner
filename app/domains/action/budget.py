"""Transactional per-member action budgets for governed execution.

An autonomous action is not the same as a device action confirmed in a
separate user interaction. Keep their quotas separate, always finite,
and never reset existing budget records or remove policy checks.
"""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import AutonomousActionBudget


AUTONOMOUS_LIMIT = 2
CONFIRMED_DEVICE_DAILY_LIMIT = 20


class BudgetExceededError(RuntimeError):
    pass


async def consume_budget(
    db: AsyncSession,
    *,
    member_id,
    domain: str,
    amount: int = 1,
    default_limit: int = AUTONOMOUS_LIMIT,
    confirmed_device: bool = False,
    now: datetime | None = None,
) -> AutonomousActionBudget:
    """Charge exactly one bounded bucket after Governance and confirmation.

    Legacy autonomous actions retain their original bucket and limit. A
    human-confirmed computer action uses a separate UTC-day bucket, whose
    limit does not silently increase if an administrator set it lower.
    """
    if amount <= 0:
        raise ValueError("Budget amount must be positive.")
    if confirmed_device:
        timestamp = now or datetime.now(timezone.utc)
        if timestamp.tzinfo is None:
            raise ValueError("Budget timestamp must be timezone-aware.")
        period = "confirmed-device:" + timestamp.astimezone(timezone.utc).date().isoformat()
        default_limit = CONFIRMED_DEVICE_DAILY_LIMIT
    else:
        # Existing autonomous budget records stay effective (no reset).
        period = "gate-period"

    row = await db.scalar(
        select(AutonomousActionBudget)
        .where(
            AutonomousActionBudget.member_id == member_id,
            AutonomousActionBudget.domain == domain,
            AutonomousActionBudget.period == period,
        )
        .with_for_update()
    )
    if row is None:
        row = AutonomousActionBudget(
            member_id=member_id,
            domain=domain,
            period=period,
            used=0,
            limit=default_limit,
        )
        db.add(row)
        await db.flush()

    if row.used + amount > row.limit:
        label = "Confirmed device daily" if confirmed_device else "Autonomous"
        raise BudgetExceededError(f"{label} action budget exceeded (limit={row.limit}).")
    row.used += amount
    await db.flush()
    return row
