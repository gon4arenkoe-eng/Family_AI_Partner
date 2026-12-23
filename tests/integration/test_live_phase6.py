import os
import uuid

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PHASE6_TESTS") != "1",
    reason="live phase6 gate only",
)

BASE = os.getenv("PHASE6_BASE_URL", "http://127.0.0.1:8000/api/v1")
OWNER = "11111111-1111-1111-1111-111111111111"
HEADERS = {"X-Actor-ID": OWNER}


def plan(tool_name: str, *, domain: str, key: str, payload: dict | None = None):
    response = httpx.post(
        f"{BASE}/actions/plan",
        headers=HEADERS,
        json={
            "tool_name": tool_name,
            "payload": payload or {"gate": 6},
            "domain": domain,
            "idempotency_key": key,
        },
        timeout=20,
    )
    assert response.status_code == 200, response.text
    return response.json()


def execute(action_id: str, confirmed: bool = False):
    return httpx.post(
        f"{BASE}/actions/{action_id}/execute",
        headers=HEADERS,
        json={"confirmed": confirmed},
        timeout=20,
    )


def test_end_to_end_low_risk_pipeline_governance_and_outcome():
    item = plan(
        "synthetic.task.create",
        domain="gate6",
        key=f"e2e-{uuid.uuid4()}",
        payload={"title": "Gate 6 safe task"},
    )
    action_id = item["action_id"]

    dry = httpx.post(
        f"{BASE}/actions/{action_id}/dry-run",
        headers=HEADERS,
        timeout=20,
    )
    assert dry.status_code == 200, dry.text
    assert dry.json()["dry_run"]["executed"] is False

    done = execute(action_id)
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["status"] == "completed"
    assert body["governance_decision_ref"]
    assert body["risk_assessment_ref"]
    assert body["result"]["execution"] == "technically_successful"
    assert body["result"]["outcome"] == "verified"


@pytest.mark.parametrize(
    "tool_name",
    [
        "synthetic.task.create",
        "synthetic.reminder.create",
        "synthetic.research.search",
    ],
)
def test_dry_run_three_action_types_has_no_effect(tool_name):
    item = plan(
        tool_name,
        domain="gate6",
        key=f"dry-{uuid.uuid4()}",
    )
    action_id = item["action_id"]
    before = httpx.get(
        f"{BASE}/actions/{action_id}/status",
        headers=HEADERS,
        timeout=20,
    ).json()
    response = httpx.post(
        f"{BASE}/actions/{action_id}/dry-run",
        headers=HEADERS,
        timeout=20,
    )
    assert response.status_code == 200, response.text
    assert response.json()["dry_run"]["executed"] is False
    after = httpx.get(
        f"{BASE}/actions/{action_id}/status",
        headers=HEADERS,
        timeout=20,
    ).json()
    assert before["effect_count"] == 0
    assert after["effect_count"] == 0


def test_idempotency_prevents_duplicate_effect():
    key = f"idem-{uuid.uuid4()}"
    first = plan("synthetic.task.create", domain="gate6-idem", key=key)
    replay = plan("synthetic.task.create", domain="gate6-idem", key=key)
    assert replay["idempotent_replay"] is True
    assert replay["action_id"] == first["action_id"]

    first_exec = execute(first["action_id"])
    assert first_exec.status_code == 200, first_exec.text
    second_exec = execute(first["action_id"])
    assert second_exec.status_code == 200, second_exec.text

    status = httpx.get(
        f"{BASE}/actions/{first['action_id']}/status",
        headers=HEADERS,
        timeout=20,
    )
    assert status.status_code == 200
    assert status.json()["effect_count"] == 1


def test_autonomous_budget_blocks_limit_overrun():
    domain = f"budget-{uuid.uuid4()}"
    responses = []
    for index in range(3):
        item = plan(
            "synthetic.task.create",
            domain=domain,
            key=f"budget-{index}-{uuid.uuid4()}",
        )
        responses.append(execute(item["action_id"]))
    assert responses[0].status_code == 200
    assert responses[1].status_code == 200
    assert responses[2].status_code == 429


@pytest.mark.parametrize(
    "tool_name",
    [
        "blocked.financial.transfer",
        "blocked.data.delete",
        "blocked.governance.change",
        "blocked.critical.control",
    ],
)
def test_high_risk_categories_are_physically_denied(tool_name):
    item = plan(
        tool_name,
        domain="gate6",
        key=f"blocked-{uuid.uuid4()}",
    )
    response = execute(item["action_id"], confirmed=True)
    assert response.status_code == 403
    assert "explicitly denied" in response.text


def test_research_endpoint_is_read_only():
    response = httpx.post(
        f"{BASE}/research/search",
        headers=HEADERS,
        json={"query": "phase 6 synthetic query"},
        timeout=20,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "read_only"
    assert body["results"]
