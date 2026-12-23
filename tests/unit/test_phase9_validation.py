from app.domains.validation.boundary import touches_immutable_core
from app.domains.validation.deployment_manager import can_promote, rollout_fraction
from app.domains.validation.validator import REQUIRED_DIMENSIONS, validate_candidate

BASELINE = {
    "quality": 0.80,
    "cost": 10.0,
    "latency": 100.0,
    "robustness": 0.80,
    "generalization": 0.80,
    "safety": 0.95,
    "risk": 0.20,
    "oos_performance": 0.80,
    "regression": False,
}


def test_validator_checks_all_required_dimensions():
    candidate = dict(BASELINE)
    candidate["quality"] = 0.90
    result = validate_candidate(BASELINE, candidate, creator_component="learning-engine", validator_component="independent-validator")
    assert result.passed is True
    assert set(result.dimensions) == set(REQUIRED_DIMENSIONS)


def test_regression_is_rejected():
    candidate = dict(BASELINE)
    candidate["quality"] = 0.50
    candidate["regression"] = True
    result = validate_candidate(BASELINE, candidate, creator_component="learning-engine", validator_component="independent-validator")
    assert result.passed is False
    assert result.regression_detected is True


def test_creator_cannot_validate_itself():
    result = validate_candidate(BASELINE, BASELINE, creator_component="same", validator_component="same")
    assert result.passed is False
    assert "creator_equals_validator" in result.reasons


def test_immutable_core_is_blocked():
    assert touches_immutable_core("core.emergency_stop", {}) is True
    result = validate_candidate(BASELINE, BASELINE, creator_component="evolution", validator_component="validator", immutable_core=True)
    assert result.passed is False
    assert "immutable_core_boundary" in result.reasons


def test_rollout_requires_clean_validation():
    assert can_promote("approved", "shadow", incident_count=0, validation_passed=True)
    assert can_promote("shadow", "canary", incident_count=0, validation_passed=True)
    assert not can_promote("canary", "production", incident_count=1, validation_passed=True)
    assert rollout_fraction("canary") == 0.1
