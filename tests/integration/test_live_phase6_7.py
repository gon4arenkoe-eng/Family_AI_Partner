import os

import pytest
import requests

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PHASE6_7_TESTS") != "1",
    reason="live Phase 6.7 check requires an authenticated running app",
)

BASE = os.getenv("FAMILY_AI_TEST_BASE_URL", "http://127.0.0.1:8000")


def headers() -> dict[str, str]:
    token = os.getenv("FAMAI_TEST_ACCESS_TOKEN", "")
    if not token:
        pytest.skip("FAMAI_TEST_ACCESS_TOKEN is required for live authenticated tests")
    return {"Authorization": f"Bearer {token}"}


def test_overview_phase6_7():
    response = requests.get(
        f"{BASE}/api/v1/app/overview",
        headers=headers(),
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()
    assert data["voice"]["provider"] == "system_browser"
    assert data["voice"]["single_voice"] is True
    assert "device" in data


def test_history_is_actor_scoped_endpoint():
    response = requests.get(
        f"{BASE}/api/v1/app/assistant/history",
        headers=headers(),
        timeout=15,
    )
    response.raise_for_status()
    assert isinstance(response.json(), list)


def test_device_status_does_not_leak_token():
    response = requests.get(
        f"{BASE}/api/v1/app/device/status",
        headers=headers(),
        timeout=15,
    )
    response.raise_for_status()
    assert "bearer " not in response.text.lower()
