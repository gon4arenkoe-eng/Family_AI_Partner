import os

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PHASE6_8_TESTS") != "1",
    reason="live Phase 6.8 check requires an authenticated running app",
)

BASE = os.getenv("FAMILY_AI_TEST_BASE_URL", "http://127.0.0.1:8000")


def auth_headers() -> dict[str, str]:
    token = os.getenv("FAMAI_TEST_ACCESS_TOKEN", "")
    if not token:
        pytest.skip("FAMAI_TEST_ACCESS_TOKEN is required for live authenticated tests")
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_phase6_8_ui_and_device_status():
    async with httpx.AsyncClient(base_url=BASE, timeout=15) as client:
        ui = await client.get("/app/")
        assert ui.status_code == 200
        status = await client.get(
            "/api/v1/app/device/status",
            headers=auth_headers(),
        )
        assert status.status_code == 200
        data = status.json()
        assert "configured" in data
        assert "online" in data
