import os

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PHASE13_TESTS") != "1",
    reason="live Phase 13 check requires a configured Computer Agent",
)

BASE = os.getenv("PHASE13_BASE_URL", "http://127.0.0.1:8000")
OWNER = os.getenv("PHASE13_ACTOR_ID", "11111111-1111-1111-1111-111111111111")


@pytest.mark.asyncio
async def test_computer_agent_discovery_is_live_and_read_only():
    async with httpx.AsyncClient(base_url=BASE, timeout=15) as client:
        response = await client.get(
            "/api/v1/devices/discover/computer_agent",
            headers={"X-Actor-ID": OWNER},
        )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["adapter"] == "computer_agent"
    assert data["count"] >= 1
    capabilities = data["devices"][0]["capabilities"]
    assert capabilities
    writes = {item["capability"] for item in capabilities if item["read_write"] == "write"}
    if data["devices"][0]["metadata"]["control_mode"] == "full":
        assert writes == {
            "computer.apps.launch",
            "computer.browser.open",
            "computer.mouse.control",
            "computer.keyboard.control",
            "computer.files.write",
            "computer.shell.run",
        }
    else:
        assert not writes
