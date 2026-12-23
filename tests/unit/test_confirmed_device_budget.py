"""Regression: confirmation must not exhaust the autonomous safety budget."""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.domains.action.budget import (
    AUTONOMOUS_LIMIT,
    CONFIRMED_DEVICE_DAILY_LIMIT,
    BudgetExceededError,
    consume_budget,
)


class FakeSession:
    def __init__(self, current=None):
        self.current = current
        self.records = []
        self.scalar = AsyncMock(side_effect=self._lookup)
        self.flush = AsyncMock()

    async def _lookup(self, stmt):
        assert "FOR UPDATE" in str(stmt)
        return self.current

    def add(self, record):
        self.current = record
        self.records.append(record)


@pytest.mark.asyncio
async def test_confirmed_device_uses_separate_finite_utc_day_bucket():
    session = FakeSession()
    member = uuid4()
    today = datetime(2026, 10, 12, 23, 59, tzinfo=timezone.utc)
    for _ in range(CONFIRMED_DEVICE_DAILY_LIMIT):
        budget = await consume_budget(
            session, member_id=member, domain="device",
            confirmed_device=True, now=today,
        )
    assert len(session.records) == 1
    assert budget.period == "confirmed-device:2026-10-12"
    assert budget.used == CONFIRMED_DEVICE_DAILY_LIMIT
    assert budget.limit == CONFIRMED_DEVICE_DAILY_LIMIT
    with pytest.raises(BudgetExceededError, match="Confirmed device daily"):
        await consume_budget(
            session, member_id=member, domain="device",
            confirmed_device=True, now=today,
        )
    assert budget.used == CONFIRMED_DEVICE_DAILY_LIMIT


@pytest.mark.asyncio
async def test_autonomous_legacy_cap_is_not_relaxed_or_reset():
    session = FakeSession()
    uid = uuid4()
    for _ in range(AUTONOMOUS_LIMIT):
        budget = await consume_budget(session, member_id=uid, domain="device")
    assert budget.period == "gate-period"
    assert budget.limit == AUTONOMOUS_LIMIT
    with pytest.raises(BudgetExceededError, match="Autonomous"):
        await consume_budget(session, member_id=uid, domain="device")
    assert budget.used == AUTONOMOUS_LIMIT


@pytest.mark.asyncio
async def test_existing_explicit_limit_lowered_by_operator_is_honored():
    record = SimpleNamespace(used=3, limit=3)
    session = FakeSession(record)
    with pytest.raises(BudgetExceededError):
        await consume_budget(
            session, member_id=uuid4(), domain="device", confirmed_device=True,
            now=datetime(2026, 10, 12, tzinfo=timezone.utc),
        )
    assert record.used == 3
    assert not session.records


@pytest.mark.asyncio
async def test_reject_nonpositive_charge_and_naive_time():
    session = FakeSession()
    with pytest.raises(ValueError, match="positive"):
        await consume_budget(session, member_id=uuid4(), domain="device", amount=0)
    with pytest.raises(ValueError, match="timezone"):
        await consume_budget(session, member_id=uuid4(), domain="device", confirmed_device=True,
                             now=datetime(2026, 10, 12))
    session.scalar.assert_not_awaited()


@pytest.mark.asyncio
async def test_new_utc_day_gets_new_bucket_without_reseting_yesterday():
    session = FakeSession()
    uid = uuid4()
    old = await consume_budget(
        session, member_id=uid, domain="device", confirmed_device=True,
        now=datetime(2026, 10, 12, 23, 59, tzinfo=timezone.utc),
    )
    # Simulate a new DB lookup for the next period. The previous row remains.
    session.current = None
    new = await consume_budget(
        session, member_id=uid, domain="device", confirmed_device=True,
        now=datetime(2026, 10, 13, 0, 0, tzinfo=timezone.utc),
    )
    assert old.period == "confirmed-device:2026-10-12"
    assert new.period == "confirmed-device:2026-10-13"
    assert old.used == 1 and new.used == 1
    assert len(session.records) == 2
