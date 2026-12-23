from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import Enum
from typing import TypeVar

T = TypeVar("T")


class ErrorClass(str, Enum):
    RETRYABLE = "retryable"
    NON_RETRYABLE = "non_retryable"


def classify_exception(exc: Exception) -> ErrorClass:
    if isinstance(
        exc,
        (TimeoutError, asyncio.TimeoutError, ConnectionError),
    ):
        return ErrorClass.RETRYABLE

    return ErrorClass.NON_RETRYABLE


async def with_timeout(
    coro: Awaitable[T],
    seconds: float,
) -> T:
    return await asyncio.wait_for(coro, timeout=seconds)


async def retry_async(
    operation: Callable[[], Awaitable[T]],
    *,
    attempts: int = 3,
    base_delay: float = 0.05,
) -> T:
    last: Exception | None = None

    for attempt in range(attempts):
        try:
            return await operation()
        except Exception as exc:
            last = exc

            if classify_exception(exc) is ErrorClass.NON_RETRYABLE:
                raise

            if attempt + 1 >= attempts:
                raise

            await asyncio.sleep(base_delay * (2**attempt))

    assert last is not None
    raise last


@dataclass
class CircuitBreaker:
    failure_threshold: int = 3
    recovery_timeout: float = 30.0
    failures: int = 0
    opened_at: float | None = None

    @property
    def is_open(self) -> bool:
        if self.opened_at is None:
            return False

        if time.monotonic() - self.opened_at >= self.recovery_timeout:
            self.failures = 0
            self.opened_at = None
            return False

        return True

    async def call(
        self,
        operation: Callable[[], Awaitable[T]],
    ) -> T:
        if self.is_open:
            raise RuntimeError("circuit_open")

        try:
            result = await operation()
            self.failures = 0
            self.opened_at = None
            return result
        except Exception:
            self.failures += 1

            if self.failures >= self.failure_threshold:
                self.opened_at = time.monotonic()

            raise
