import os

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PHASE7_TESTS") != "1",
    reason="live phase7 gate only",
)

BASE = os.getenv("PHASE7_BASE_URL", "http://127.0.0.1:8000/api/v1")
OWNER = "11111111-1111-1111-1111-111111111111"
ADULT = "22222222-2222-2222-2222-222222222222"
TEEN = "33333333-3333-3333-3333-333333333333"
GUEST = "55555555-5555-5555-5555-555555555555"


def headers(actor: str) -> dict[str, str]:
    return {"X-Actor-ID": actor}


def test_relationship_requires_actor_participation_and_exposes_uncertainty():
    created = httpx.post(
        f"{BASE}/family/relationships",
        headers=headers(OWNER),
        json={
            "member_a_id": OWNER,
            "member_b_id": ADULT,
            "relationship_type": "partner",
            "source_type": "explicit",
            "confidence": 1.0,
            "evidence_refs": ["synthetic:gate7"],
        },
        timeout=20,
    )
    assert created.status_code == 200, created.text

    denied = httpx.post(
        f"{BASE}/family/relationships",
        headers=headers(OWNER),
        json={
            "member_a_id": ADULT,
            "member_b_id": TEEN,
            "relationship_type": "family",
            "source_type": "explicit",
            "confidence": 1.0,
        },
        timeout=20,
    )
    assert denied.status_code == 403, denied.text

    state = httpx.get(f"{BASE}/family/state", headers=headers(OWNER), timeout=20)
    assert state.status_code == 200, state.text
    body = state.json()
    assert body["relationship_count"] >= 1
    assert body["uncertainty"]["relationship_inference_policy"] == "no_mind_reading"
    assert body["uncertainty"]["accepted_evidence"] == [
        "explicit",
        "historical_pattern",
        "observable",
    ]


def test_private_adult_signal_does_not_leak_to_owner():
    private_signal = httpx.post(
        f"{BASE}/family/load",
        headers=headers(ADULT),
        json={
            "owner_id": ADULT,
            "signal_type": "stress",
            "value": 0.9,
            "confidence": 1.0,
            "source_type": "explicit",
            "privacy_domain": "private_notes",
            "source_ref": "synthetic-private",
        },
        timeout=20,
    )
    assert private_signal.status_code == 200, private_signal.text

    adult_view = httpx.get(f"{BASE}/family/load", headers=headers(ADULT), timeout=20)
    assert adult_view.status_code == 200, adult_view.text
    assert any(item["source_ref"] == "synthetic-private" for item in adult_view.json())

    owner_view = httpx.get(f"{BASE}/family/load", headers=headers(OWNER), timeout=20)
    assert owner_view.status_code == 200, owner_view.text
    assert all(item["source_ref"] != "synthetic-private" for item in owner_view.json())

    owner_state = httpx.get(f"{BASE}/family/state", headers=headers(OWNER), timeout=20)
    assert owner_state.status_code == 200, owner_state.text
    explicit = owner_state.json()["explicit_emotional_context"]
    assert all(item["owner_id"] != ADULT for item in explicit)


def test_owner_may_record_minor_signal_but_not_other_adult_signal():
    child_signal = httpx.post(
        f"{BASE}/family/load",
        headers=headers(OWNER),
        json={
            "owner_id": TEEN,
            "signal_type": "schedule_pressure",
            "value": 0.6,
            "confidence": 0.8,
            "source_type": "observable",
            "privacy_domain": "general",
        },
        timeout=20,
    )
    assert child_signal.status_code == 200, child_signal.text

    adult_signal = httpx.post(
        f"{BASE}/family/load",
        headers=headers(OWNER),
        json={
            "owner_id": ADULT,
            "signal_type": "stress",
            "value": 0.6,
            "confidence": 0.8,
            "source_type": "observable",
            "privacy_domain": "general",
        },
        timeout=20,
    )
    assert adult_signal.status_code == 403, adult_signal.text


def test_rituals_responsibilities_and_guest_boundary():
    ritual = httpx.post(
        f"{BASE}/family/rituals",
        headers=headers(OWNER),
        json={"title": "Gate 7 dinner", "frequency": "weekly"},
        timeout=20,
    )
    assert ritual.status_code == 200, ritual.text

    responsibility = httpx.post(
        f"{BASE}/family/responsibilities",
        headers=headers(OWNER),
        json={
            "member_id": TEEN,
            "responsibility": "Gate 7 synthetic responsibility",
            "privacy_domain": "general",
        },
        timeout=20,
    )
    assert responsibility.status_code == 200, responsibility.text

    guest_ritual = httpx.post(
        f"{BASE}/family/rituals",
        headers=headers(GUEST),
        json={"title": "Guest ritual", "frequency": "daily"},
        timeout=20,
    )
    assert guest_ritual.status_code == 403, guest_ritual.text

    listed = httpx.get(f"{BASE}/family/rituals", headers=headers(OWNER), timeout=20)
    assert listed.status_code == 200, listed.text
    assert any(item["title"] == "Gate 7 dinner" for item in listed.json())
