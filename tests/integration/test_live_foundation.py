import os
import uuid

import httpx
import pytest

RUN = os.getenv("RUN_LIVE_PHASE1_TESTS") == "1"
pytestmark = pytest.mark.skipif(not RUN, reason="live Phase 1 tests disabled")


def test_health_and_correlation():
    correlation = str(uuid.uuid4())
    r = httpx.get(
        "http://localhost:8000/health/live",
        headers={"X-Correlation-ID": correlation},
        timeout=10,
    )
    assert r.status_code == 200
    assert r.headers["X-Correlation-ID"] == correlation


def test_readiness():
    r = httpx.get("http://localhost:8000/health/ready", timeout=10)
    assert r.status_code == 200
    assert r.json()["status"] == "ready"


def test_idempotency_required():
    r = httpx.post(
        "http://localhost:8000/api/v1/platform/ping",
        json={"effect_key": "missing-key", "value": "x"},
        timeout=10,
    )
    assert r.status_code == 400
