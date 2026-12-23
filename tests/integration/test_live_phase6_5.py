import os
import uuid

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PHASE6_5_TESTS") != "1",
    reason="live phase 6.5 gate only",
)

BASE = os.getenv("PHASE6_5_BASE_URL", "http://127.0.0.1:8000")
OWNER = "11111111-1111-1111-1111-111111111111"
HEADERS = {"X-Actor-ID": OWNER}


def test_family_app_is_served():
    response = httpx.get(f"{BASE}/app/", timeout=20)
    assert response.status_code == 200
    assert "Family AI Partner" in response.text
    assert "Ассистент" in response.text


def test_overview_is_human_facing():
    response = httpx.get(f"{BASE}/api/v1/app/overview", headers=HEADERS, timeout=20)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["actor"]["role"] == "owner"
    assert len(body["members"]) == 5
    assert "counts" in body
    assert "recent_tasks" in body


def test_quick_task_is_created_and_visible():
    response = httpx.post(
        f"{BASE}/api/v1/app/tasks",
        headers=HEADERS,
        json={"title": "Проверить интерфейс Family AI"},
        timeout=20,
    )
    assert response.status_code == 200, response.text
    task_id = response.json()["id"]

    listing = httpx.get(f"{BASE}/api/v1/app/tasks", headers=HEADERS, timeout=20)
    assert listing.status_code == 200
    assert task_id in {item["id"] for item in listing.json()}


@pytest.mark.parametrize(
    ("message", "title"),
    [
        ("создай задачу Купить молоко", "Купить молоко"),
        ("Фима, добавь дело: позвонить врачу", "позвонить врачу"),
    ],
)
def test_chat_creates_task_without_json_workflow(message, title):
    response = httpx.post(
        f"{BASE}/api/v1/app/assistant/message",
        headers=HEADERS,
        json={"message": message},
        timeout=20,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["kind"] == "task_created"
    assert title in body["message"]

    listing = httpx.get(f"{BASE}/api/v1/app/tasks", headers=HEADERS, timeout=20)
    assert listing.status_code == 200, listing.text
    assert any(item["id"] == body["data"]["id"] and item["title"] == title for item in listing.json())


def test_chat_lists_and_completes_active_task():
    def message(text):
        response = httpx.post(
            f"{BASE}/api/v1/app/assistant/message", headers=HEADERS, json={"message": text}, timeout=20,
        )
        assert response.status_code == 200, response.text
        return response.json()

    title = f"Проверить список дел {uuid.uuid4()}"
    created = message(f"Добавь дело: {title}")
    assert created["kind"] == "task_created"
    task_id = created["data"]["id"]
    assert any(item["id"] == task_id for item in message("Покажи дела")["data"])

    completed = message(f"Выполнил дело: «{title.upper()}»")
    assert completed["kind"] == "task_completed"
    assert completed["data"] == {"id": task_id, "status": "done"}
    assert message(f"Выполнил дело: {title}")["kind"] == "task_already_completed"
    assert all(item["id"] != task_id for item in message("Покажи дела")["data"])

    listing = httpx.get(f"{BASE}/api/v1/app/tasks", headers=HEADERS, timeout=20)
    assert listing.status_code == 200, listing.text
    assert any(item["id"] == task_id and item["status"] == "done" for item in listing.json())


def test_chat_can_save_memory():
    response = httpx.post(
        f"{BASE}/api/v1/app/assistant/message",
        headers=HEADERS,
        json={"message": "запомни тестовый факт интерфейса"},
        timeout=20,
    )
    assert response.status_code == 200, response.text
    assert response.json()["kind"] == "memory_saved"

    listing = httpx.get(f"{BASE}/api/v1/app/memory", headers=HEADERS, timeout=20)
    assert listing.status_code == 200
    assert any(
        item["content"].get("text") == "тестовый факт интерфейса"
        for item in listing.json()
    )


def test_profile_privacy_isolated_tasks():
    adult = "22222222-2222-2222-2222-222222222222"
    adult_tasks = httpx.get(
        f"{BASE}/api/v1/app/tasks",
        headers={"X-Actor-ID": adult},
        timeout=20,
    )
    assert adult_tasks.status_code == 200
    assert all(item["title"] != "Проверить интерфейс Family AI" for item in adult_tasks.json())
