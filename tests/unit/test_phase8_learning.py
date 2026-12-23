import pytest

from app.domains.learning.error_engine import REQUIRED_QUESTION, assess_error
from app.domains.learning.experiment_engine import evaluate_experiment
from app.domains.learning.metrics import compare_metrics, detect_goal_drift, value_of_information
from app.domains.learning.rule_lifecycle import validate_transition


def test_significant_error_has_root_cause_and_required_question():
    result = assess_error({"quality": 0.9}, {"quality": 0.3})
    assert result.significant is True
    assert result.root_cause_hypothesis
    assert REQUIRED_QUESTION.startswith("Почему")


def test_multi_objective_before_after_and_validation_pipeline():
    result = evaluate_experiment(
        before={"quality": 0.60, "latency": 0.70},
        after={"quality": 0.82, "latency": 0.50},
        directions={"latency": "lower_better"},
        weights={"quality": 0.7, "latency": 0.3},
        stage_results={"backtest": True, "oos": True, "stress_test": True},
        significance=0.95,
    )
    assert result["validated"] is True
    assert result["weighted_delta"] > 0
    assert result["heldout_validation"] is True


def test_rule_cannot_skip_validated_state():
    with pytest.raises(ValueError):
        validate_transition("experimental", "active")
    validate_transition("experimental", "validated")
    validate_transition("validated", "active")


def test_value_of_information_and_goal_drift():
    assert value_of_information(uncertainty=0.8, impact=0.9, information_cost=0.1) > 0.5
    drift = detect_goal_drift({"goal_alignment": 0.9}, {"goal_alignment": 0.5}, {"goal_alignment": 0.1})
    assert drift["drift_detected"] is True
    assert drift["drifted_metrics"] == ["goal_alignment"]


def test_compare_metrics_requires_shared_metric():
    with pytest.raises(ValueError):
        compare_metrics({"a": 1.0}, {"b": 2.0})
