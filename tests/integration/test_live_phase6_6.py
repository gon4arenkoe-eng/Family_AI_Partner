import os

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PHASE6_6_TESTS") != "1",
    reason="live phase 6.6 gate only",
)

BASE = os.getenv("PHASE6_6_BASE_URL", "http://127.0.0.1:8000")
OWNER = "11111111-1111-1111-1111-111111111111"
ADULT = "22222222-2222-2222-2222-222222222222"


def headers(actor=OWNER):
    return {"X-Actor-ID": actor}


def test_profile_display_name_can_be_saved():
    response = httpx.put(
        f"{BASE}/api/v1/app/profile",
        headers=headers(),
        json={"display_name": "Тестовый владелец"},
        timeout=20,
    )
    assert response.status_code == 200, response.text
    assert response.json()["display_name"] == "Тестовый владелец"

    overview = httpx.get(
        f"{BASE}/api/v1/app/overview",
        headers=headers(),
        timeout=20,
    )
    assert overview.status_code == 200
    assert overview.json()["actor"]["display_name"] == "Тестовый владелец"


def test_profile_names_are_isolated():
    owner = httpx.get(
        f"{BASE}/api/v1/app/overview",
        headers=headers(OWNER),
        timeout=20,
    ).json()
    adult = httpx.get(
        f"{BASE}/api/v1/app/overview",
        headers=headers(ADULT),
        timeout=20,
    ).json()

    assert owner["actor"]["id"] != adult["actor"]["id"]
    assert owner["actor"]["display_name"] != ""


def test_ai_status_never_returns_api_key():
    response = httpx.get(
        f"{BASE}/api/v1/app/ai/status",
        headers=headers(),
        timeout=20,
    )
    assert response.status_code == 200
    body = response.json()
    assert "api_key" not in body
    assert "api_key_present" in body


def test_unconfigured_ai_fails_closed_but_local_commands_work():
    status = httpx.get(
        f"{BASE}/api/v1/app/ai/status",
        headers=headers(),
        timeout=20,
    ).json()

    local = httpx.post(
        f"{BASE}/api/v1/app/assistant/message",
        headers=headers(),
        json={"message": "создай задачу Проверить Phase 6.6"},
        timeout=20,
    )
    assert local.status_code == 200
    assert local.json()["kind"] == "task_created"

    if not status["configured"]:
        chat = httpx.post(
            f"{BASE}/api/v1/app/assistant/message",
            headers=headers(),
            json={"message": "Расскажи, чем ты можешь мне помочь"},
            timeout=20,
        )
        assert chat.status_code == 200
        assert chat.json()["kind"] == "provider_required"
