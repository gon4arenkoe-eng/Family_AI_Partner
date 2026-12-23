import os
from datetime import datetime, timezone

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PHASE3_TESTS") != "1",
    reason="live phase3 gate only",
)

BASE = os.getenv("PHASE3_BASE_URL", "http://127.0.0.1:8000/api/v1")
OWNER = "11111111-1111-1111-1111-111111111111"
ADULT = "22222222-2222-2222-2222-222222222222"


def payload(owner, subject, value, domain="general", importance=0.5):
    now = datetime.now(timezone.utc).isoformat()
    return {
        "owner_id": owner,
        "memory_type": "fact",
        "content": {"subject": subject, "value": value},
        "epistemic_status": "fact",
        "confidence": 0.9,
        "importance": importance,
        "source": "phase3-live-test",
        "provenance": {
            "source": "phase3-live-test",
            "timestamp": now,
            "confidence": 0.9,
            "owner": owner,
            "scope": domain,
        },
        "privacy_domain": domain,
        "derived_from_ids": [],
        "is_sensitive": False,
    }


def test_provenance_and_contradiction_are_explicit():
    headers = {"X-Actor-ID": ADULT}
    first = httpx.post(
        f"{BASE}/memory",
        headers=headers,
        json=payload(ADULT, "favorite_drink", "tea", "private_notes"),
        timeout=20,
    )
    assert first.status_code == 200, first.text
    assert first.json()["conflict_detected"] is False

    second = httpx.post(
        f"{BASE}/memory",
        headers=headers,
        json=payload(ADULT, "favorite_drink", "coffee", "private_notes"),
        timeout=20,
    )
    assert second.status_code == 200, second.text
    assert second.json()["conflict_detected"] is True
    assert second.json()["contradiction_ids"]

    bad = payload(ADULT, "broken", "x")
    del bad["provenance"]["scope"]
    response = httpx.post(
        f"{BASE}/memory",
        headers=headers,
        json=bad,
        timeout=20,
    )
    assert response.status_code == 422


def test_privacy_aware_retrieval_blocks_other_adult_private_memory():
    response = httpx.get(
        f"{BASE}/memory/search",
        headers={"X-Actor-ID": OWNER},
        params={"q": "favorite drink", "owner_id": ADULT},
        timeout=20,
    )
    assert response.status_code == 200, response.text
    assert response.json()["items"] == []

    own = httpx.get(
        f"{BASE}/memory/search",
        headers={"X-Actor-ID": ADULT},
        params={"q": "favorite drink", "owner_id": ADULT},
        timeout=20,
    )
    assert own.status_code == 200, own.text
    assert len(own.json()["items"]) >= 2


def test_memory_budget_caps_context_and_keeps_high_importance():
    headers = {"X-Actor-ID": OWNER}
    for i in range(5):
        response = httpx.post(
            f"{BASE}/memory",
            headers=headers,
            json=payload(
                OWNER,
                f"budget_{i}",
                "important" if i == 4 else f"value_{i}",
                "general",
                1.0 if i == 4 else 0.1,
            ),
            timeout=20,
        )
        assert response.status_code == 200, response.text

    result = httpx.get(
        f"{BASE}/memory/search",
        headers=headers,
        params={"q": "budget important", "owner_id": OWNER, "max_items": 2},
        timeout=20,
    )
    assert result.status_code == 200, result.text
    items = result.json()["items"]
    assert len(items) <= 2
    assert any(item["importance"] == 1.0 for item in items)
