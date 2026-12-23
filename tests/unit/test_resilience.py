import asyncio

import pytest

from app.core.errors.resilience import CircuitBreaker, retry_async, with_timeout


@pytest.mark.asyncio
async def test_timeout():
    async def slow():
        await asyncio.sleep(0.2)
        return 1

    with pytest.raises(asyncio.TimeoutError):
        await with_timeout(slow(), 0.01)


@pytest.mark.asyncio
async def test_retry_succeeds_after_retryable_failures():
    state = {"n": 0}

    async def flaky():
        state["n"] += 1
        if state["n"] < 3:
            raise ConnectionError("temporary")
        return "ok"

    assert await retry_async(flaky, attempts=3, base_delay=0.001) == "ok"
    assert state["n"] == 3


@pytest.mark.asyncio
async def test_circuit_breaker_opens():
    breaker = CircuitBreaker(failure_threshold=2, recovery_timeout=60)

    async def fail():
        raise ConnectionError("down")

    for _ in range(2):
        with pytest.raises(ConnectionError):
            await breaker.call(fail)

    with pytest.raises(RuntimeError, match="circuit_open"):
        await breaker.call(fail)
