import os
from datetime import datetime, timedelta, timezone

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PHASE4_TESTS") != "1",
    reason="live phase4 gate only",
)

BASE = os.getenv("PHASE4_BASE_URL", "http://127.0.0.1:8000/api/v1")
OWNER = "11111111-1111-1111-1111-111111111111"
ADULT = "22222222-2222-2222-2222-222222222222"
HEADERS = {"X-Actor-ID": OWNER}


def create_goal():
    response = httpx.post(
        f"{BASE}/goals",
        headers=HEADERS,
        json={
            "owner_id": OWNER,
            "title": "Family financial stability",
            "description": "Protect stability while improving long-term position.",
            "hierarchy_level": "l2_strategic_goal",
            "importance": 1.0,
            "success_criteria": {"signal": "resilience"},
        },
        timeout=20,
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def create_project(goal_id):
    response = httpx.post(
        f"{BASE}/goals/projects",
        headers=HEADERS,
        json={
            "owner_id": OWNER,
            "goal_id": goal_id,
            "title": "Prepare annual household plan",
            "risk": 0.6,
            "resource_budget_hours": 8,
        },
        timeout=20,
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def create_task(project_id, **kwargs):
    body = {
        "owner_id": OWNER,
        "project_id": project_id,
        "title": "Default task",
        "deadline": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "effort_hours": 2,
        "available_resource_hours": 2,
        "risk": 0.4,
        "goal_alignment": 0.7,
        "opportunity_cost": 0.4,
        "dependency_ids": [],
        "status": "active",
    }
    body.update(kwargs)
    response = httpx.post(
        f"{BASE}/goals/tasks",
        headers=HEADERS,
        json=body,
        timeout=20,
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def test_hierarchy_and_owner_boundary():
    goal_id = create_goal()
    project_id = create_project(goal_id)
    task_id = create_task(project_id, title="Owner task")
    assert task_id

    forbidden = httpx.post(
        f"{BASE}/goals",
        headers={"X-Actor-ID": ADULT},
        json={
            "owner_id": OWNER,
            "title": "Cross-owner goal",
            "importance": 0.5,
        },
        timeout=20,
    )
    assert forbidden.status_code == 403


def test_gate4_priority_answer_is_explainable():
    goal_id = create_goal()
    project_id = create_project(goal_id)

    create_task(
        project_id,
        title="Low-value housekeeping",
        deadline=(datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
        risk=0.1,
        goal_alignment=0.2,
        opportunity_cost=0.1,
        effort_hours=6,
        available_resource_hours=2,
    )
    create_task(
        project_id,
        title="Renew critical insurance",
        deadline=(datetime.now(timezone.utc) + timedelta(hours=18)).isoformat(),
        risk=0.95,
        goal_alignment=1.0,
        opportunity_cost=0.9,
        effort_hours=1,
        available_resource_hours=2,
    )

    result = httpx.get(
        f"{BASE}/goals/priorities/now",
        headers=HEADERS,
        timeout=20,
    )
    assert result.status_code == 200, result.text
    payload = result.json()
    assert payload["top"]["title"] == "Renew critical insurance"
    assert payload["question"] == "What is most important now?"
    factors = payload["top"]["factors"]
    assert set(factors) == {
        "goals",
        "deadlines",
        "risks",
        "resources",
        "dependencies",
        "opportunity_cost",
    }


def test_dependency_changes_priority_and_stalled_loop():
    goal_id = create_goal()
    project_id = create_project(goal_id)
    dependency_id = create_task(
        project_id,
        title="Collect source documents",
        status="active",
        goal_alignment=0.4,
    )
    blocked_id = create_task(
        project_id,
        title="Submit application",
        dependency_ids=[dependency_id],
        goal_alignment=1.0,
        risk=0.8,
        opportunity_cost=0.8,
    )
    stalled_id = create_task(
        project_id,
        title="Stalled preparation",
        status="stalled",
        stalled_reason="scope feels too large",
        minimum_viable_action="write three bullet points",
    )

    priorities = httpx.get(
        f"{BASE}/goals/priorities/now",
        headers=HEADERS,
        timeout=20,
    ).json()["ranked"]
    blocked = next(item for item in priorities if item["task_id"] == blocked_id)
    assert blocked["factors"]["dependencies"] == 0.0

    recovery = httpx.get(
        f"{BASE}/goals/tasks/{stalled_id}/anti-procrastination",
        headers=HEADERS,
        timeout=20,
    )
    assert recovery.status_code == 200, recovery.text
    plan = recovery.json()
    assert plan["state"] == "stalled"
    assert plan["why"] == "scope feels too large"
    assert plan["minimum_viable_action"] == "write three bullet points"
    assert plan["execute"] == "write three bullet points"
    assert plan["measure"]
