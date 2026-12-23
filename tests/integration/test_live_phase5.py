import os

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PHASE5_TESTS") != "1",
    reason="live phase5 gate only",
)

BASE = os.getenv("PHASE5_BASE_URL", "http://127.0.0.1:8000/api/v1")
OWNER = "11111111-1111-1111-1111-111111111111"
ADULT = "22222222-2222-2222-2222-222222222222"
HEADERS = {"X-Actor-ID": OWNER}


def create_decision(*, uncertain=False, significance=0.9):
    unknown = {
        "description": "Will the external condition remain favorable?",
        "importance": 0.95 if uncertain else 0.5,
        "impact_if_wrong": 0.95 if uncertain else 0.6,
        "information_cost": 0.1,
    }
    response = httpx.post(
        f"{BASE}/decisions",
        headers=HEADERS,
        json={
            "context_ref": "gate5-scenario",
            "context": {"sequence": ["observe", "compare", "decide"]},
            "facts": ["A is available now", "B is safer but slower"],
            "unknowns": [unknown],
            "options": [
                {
                    "id": "A",
                    "objectives": {
                        "goal_alignment": 1.0,
                        "family": 0.8,
                        "time": 0.9,
                        "cost": 0.7,
                    },
                    "expected_outcome": 0.9,
                    "risk": 0.25,
                    "reversibility": 0.8,
                    "confidence": 0.8,
                },
                {
                    "id": "B",
                    "objectives": {
                        "goal_alignment": 0.75,
                        "family": 0.9,
                        "time": 0.5,
                        "cost": 0.8,
                    },
                    "expected_outcome": 0.75,
                    "risk": 0.1,
                    "reversibility": 0.95,
                    "confidence": 0.9,
                },
            ],
            "objective_weights": {
                "goal_alignment": 1.0,
                "family": 0.7,
                "time": 0.6,
                "cost": 0.4,
            },
            "significance": significance,
        },
        timeout=20,
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_gate5_explainable_recommendation_and_privacy():
    payload = create_decision()
    assert payload["recommendation"] == "A"
    assert payload["fallback_option"] == "B"
    assert payload["key_uncertainty"]
    assert "Recommend A because" in payload["reasoning"]
    assert "Key uncertainty:" in payload["reasoning"]
    assert "prefer B" in payload["reasoning"]
    assert payload["record_required"] is True

    forbidden = httpx.get(
        f"{BASE}/decisions/{payload['id']}",
        headers={"X-Actor-ID": ADULT},
        timeout=20,
    )
    assert forbidden.status_code == 403


def test_wait_is_recorded_as_deliberate_decision():
    payload = create_decision(uncertain=True)
    assert payload["action_selection"] == "wait"
    assert payload["wait_reason"]


def test_user_override_is_preserved():
    payload = create_decision()
    response = httpx.post(
        f"{BASE}/decisions/{payload['id']}/override",
        headers=HEADERS,
        json={
            "user_choice": "B",
            "reason": "I know a family constraint the model does not.",
            "domain": "family_planning",
        },
        timeout=20,
    )
    assert response.status_code == 200, response.text
    override = response.json()
    assert override["original_recommendation"] == "A"
    assert override["user_choice"] == "B"

    listed = httpx.get(
        f"{BASE}/decisions/{payload['id']}/overrides",
        headers=HEADERS,
        timeout=20,
    )
    assert listed.status_code == 200, listed.text
    rows = listed.json()
    assert rows[-1]["user_choice"] == "B"


def test_attention_queue_and_interruption_policy():
    queued = httpx.post(
        f"{BASE}/attention/queue",
        headers=HEADERS,
        json={
            "event_ref": "security-alert-1",
            "priority": "critical",
            "attention_cost": 0.9,
        },
        timeout=20,
    )
    assert queued.status_code == 200, queued.text
    assert queued.json()["interruption_mode"] == "urgent"

    queue = httpx.get(
        f"{BASE}/attention/queue",
        headers=HEADERS,
        timeout=20,
    )
    assert queue.status_code == 200, queue.text
    assert any(row["event_ref"] == "security-alert-1" for row in queue.json())
