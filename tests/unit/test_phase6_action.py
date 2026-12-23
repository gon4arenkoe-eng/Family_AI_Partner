from app.domains.action.dry_run import build_dry_run
from app.domains.action.policy import autonomous_capability_allowed, category_allowed
from app.domains.action.quarantine import should_quarantine
from app.domains.action.state_machine import ActionStatus, may_transition


def test_blocked_categories_are_explicit():
    assert category_allowed("financial") is False
    assert category_allowed("destructive") is False
    assert category_allowed("governance_change") is False
    assert category_allowed("critical_infrastructure") is False


def test_phase6_autonomy_is_allowlisted():
    assert autonomous_capability_allowed("task.create") is True
    assert autonomous_capability_allowed("money.transfer") is False


def test_dry_run_has_no_side_effects():
    result = build_dry_run(
        tool_name="synthetic.task.create",
        capability="task.create",
        payload={"title": "test"},
    )
    assert result["executed"] is False
    assert result["side_effects"] == []


def test_action_state_machine():
    assert may_transition(ActionStatus.PLANNED, ActionStatus.VALIDATED)
    assert not may_transition(ActionStatus.PLANNED, ActionStatus.COMPLETED)


def test_anomaly_goes_to_quarantine():
    assert should_quarantine(
        expected={"operation": "task.create"},
        actual={"operation": "task.create", "verified": False},
    )
