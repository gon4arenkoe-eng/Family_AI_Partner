from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.domains.goals.anti_procrastination import build_recovery_plan
from app.domains.goals.models import WorkStatus
from app.domains.goals.priority_engine import evaluate_task


def task(**overrides):
    defaults = {
        "title": "task",
        "status": WorkStatus.ACTIVE.value,
        "deadline": datetime.now(timezone.utc) + timedelta(days=1),
        "effort_hours": 2.0,
        "available_resource_hours": 2.0,
        "risk": 0.5,
        "goal_alignment": 0.8,
        "opportunity_cost": 0.5,
        "stalled_reason": None,
        "minimum_viable_action": None,
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_priority_engine_exposes_gate4_factors():
    result = evaluate_task(task(), dependencies_done=True)
    assert result.score > 0
    assert len(result.rationale) == 6
    text = " ".join(result.rationale)
    for factor in (
        "goal_alignment",
        "deadline_urgency",
        "risk",
        "resource_fit",
        "dependency_readiness",
        "opportunity_cost",
    ):
        assert factor in text


def test_blocked_dependency_reduces_score():
    ready = evaluate_task(task(), dependencies_done=True)
    blocked = evaluate_task(task(), dependencies_done=False)
    assert ready.score > blocked.score


def test_anti_procrastination_has_full_loop():
    item = task(
        status=WorkStatus.STALLED.value,
        stalled_reason="unclear first step",
        minimum_viable_action="open the document",
    )
    plan = build_recovery_plan(item)
    assert plan.state == "stalled"
    assert plan.why == "unclear first step"
    assert plan.minimum_viable_action == "open the document"
    assert plan.execute == "open the document"
    assert plan.measure
