import os

import httpx
import pytest

pytestmark = pytest.mark.skipif(os.getenv("RUN_LIVE_PHASE8_TESTS") != "1", reason="live phase8 gate only")
BASE = os.getenv("PHASE8_BASE_URL", "http://127.0.0.1:8000/api/v1")
OWNER = "11111111-1111-1111-1111-111111111111"
ADULT = "22222222-2222-2222-2222-222222222222"


def h(actor=OWNER):
    return {"X-Actor-ID": actor}


def test_full_learning_cycle_and_before_after():
    outcome = httpx.post(
        f"{BASE}/learning/outcomes",
        headers=h(),
        json={"capability": "gate8.recommendation", "decision_ref": "gate8:d1", "expected": {"quality": 0.9}, "actual": {"quality": 0.4}},
        timeout=20,
    )
    assert outcome.status_code == 200, outcome.text
    assert outcome.json()["significant_error"] is True
    error_id = outcome.json()["error_id"]

    errors = httpx.get(f"{BASE}/learning/errors", headers=h(), timeout=20)
    assert errors.status_code == 200, errors.text
    err = next(x for x in errors.json() if x["id"] == error_id)
    assert err["root_cause_hypothesis"]
    assert "Почему" in err["required_question"]

    hypothesis = httpx.post(
        f"{BASE}/learning/hypotheses",
        headers=h(),
        json={
            "source_error_id": error_id,
            "description": "Increase verification before recommendation",
            "mechanism": "A verification pass reduces unsupported recommendations",
            "predicted_effect": {"quality": "+0.15", "error_rate": "-0.10"},
            "scope": {"domain": "gate8"},
            "uncertainty": 0.7,
            "impact": 0.9,
            "information_cost": 0.1,
        },
        timeout=20,
    )
    assert hypothesis.status_code == 200, hypothesis.text
    hid = hypothesis.json()["id"]

    experiment = httpx.post(
        f"{BASE}/learning/experiments",
        headers=h(),
        json={
            "hypothesis_id": hid,
            "control_group": {"policy": "baseline"},
            "treatment_group": {"policy": "verification_pass"},
            "metrics": {"quality": "higher_better", "error_rate": "lower_better"},
            "objective_weights": {"quality": 0.7, "error_rate": 0.3},
            "mode": "offline",
        },
        timeout=20,
    )
    assert experiment.status_code == 200, experiment.text
    eid = experiment.json()["id"]

    evaluated = httpx.post(
        f"{BASE}/learning/experiments/{eid}/evaluate",
        headers=h(),
        json={
            "before": {"quality": 0.60, "error_rate": 0.30},
            "after": {"quality": 0.82, "error_rate": 0.15},
            "directions": {"error_rate": "lower_better"},
            "stage_results": {"backtest": True, "oos": True, "stress_test": True},
            "significance": 0.95,
            "sample_size_before": 40,
            "sample_size_after": 40,
            "capability": "gate8.recommendation",
        },
        timeout=20,
    )
    assert evaluated.status_code == 200, evaluated.text
    assert evaluated.json()["validated"] is True
    assert evaluated.json()["weighted_delta"] > 0

    validated_h = httpx.post(f"{BASE}/learning/hypotheses/{hid}/transition", headers=h(), json={"target_status": "validated"}, timeout=20)
    assert validated_h.status_code == 200, validated_h.text

    rule = httpx.post(
        f"{BASE}/learning/rules",
        headers=h(),
        json={"hypothesis_id": hid, "experiment_id": eid, "capability": "gate8.recommendation", "rule_definition": {"verification_pass": True}, "scope": {"domain": "gate8"}},
        timeout=20,
    )
    assert rule.status_code == 200, rule.text
    rid = rule.json()["id"]
    assert rule.json()["status"] == "experimental"

    skip = httpx.post(f"{BASE}/learning/rules/{rid}/transition", headers=h(), json={"target_status": "active", "reason": "must fail"}, timeout=20)
    assert skip.status_code == 409, skip.text

    validated = httpx.post(f"{BASE}/learning/rules/{rid}/transition", headers=h(), json={"target_status": "validated", "reason": "full experiment passed"}, timeout=20)
    assert validated.status_code == 200, validated.text
    active = httpx.post(f"{BASE}/learning/rules/{rid}/transition", headers=h(), json={"target_status": "active", "reason": "manual activation after validation"}, timeout=20)
    assert active.status_code == 200, active.text
    assert active.json()["status"] == "active"

    metrics = httpx.get(f"{BASE}/metrics/before-after/gate8.recommendation", headers=h(), timeout=20)
    assert metrics.status_code == 200, metrics.text
    assert metrics.json()["objective_measurement"] is True
    assert metrics.json()["before"] and metrics.json()["after"]


def test_owner_scoped_learning_privacy_and_goal_drift():
    owner_errors = httpx.get(f"{BASE}/learning/errors", headers=h(OWNER), timeout=20)
    adult_errors = httpx.get(f"{BASE}/learning/errors", headers=h(ADULT), timeout=20)
    assert owner_errors.status_code == 200 and adult_errors.status_code == 200
    owner_ids = {x["id"] for x in owner_errors.json()}
    adult_ids = {x["id"] for x in adult_errors.json()}
    assert owner_ids.isdisjoint(adult_ids)

    drift = httpx.post(
        f"{BASE}/learning/goal-drift/check",
        headers=h(),
        json={"target": {"goal_alignment": 0.9, "family_impact": 0.8}, "actual": {"goal_alignment": 0.5, "family_impact": 0.78}, "tolerances": {"goal_alignment": 0.1, "family_impact": 0.1}},
        timeout=20,
    )
    assert drift.status_code == 200, drift.text
    assert drift.json()["drift_detected"] is True
    assert "goal_alignment" in drift.json()["drifted_metrics"]


def test_human_override_is_ingested_as_learning_signal():
    decision = httpx.post(
        f"{BASE}/decisions",
        headers=h(),
        json={
            "context_ref": "gate8:override",
            "context": {"domain": "gate8"},
            "facts": ["synthetic gate 8"],
            "unknowns": [],
            "options": [
                {
                    "id": "option-a",
                    "objectives": {"goal_alignment": 0.8},
                    "expected_outcome": 0.8,
                    "risk": 0.1,
                    "reversibility": 0.9,
                    "confidence": 0.8,
                },
                {
                    "id": "option-b",
                    "objectives": {"goal_alignment": 0.6},
                    "expected_outcome": 0.6,
                    "risk": 0.1,
                    "reversibility": 0.9,
                    "confidence": 0.8,
                },
            ],
            "objective_weights": {"goal_alignment": 1.0},
            "significance": 0.7,
        },
        timeout=20,
    )
    assert decision.status_code == 200, decision.text
    did = decision.json()["id"]

    override = httpx.post(
        f"{BASE}/decisions/{did}/override",
        headers=h(),
        json={"user_choice": "option-b", "reason": "synthetic learning signal", "domain": "gate8"},
        timeout=20,
    )
    assert override.status_code == 200, override.text

    ingested = httpx.post(f"{BASE}/learning/overrides/ingest", headers=h(), timeout=20)
    assert ingested.status_code == 200, ingested.text
    assert ingested.json()["seen"] >= 1
    assert ingested.json()["ingested"] >= 1

    idempotent = httpx.post(f"{BASE}/learning/overrides/ingest", headers=h(), timeout=20)
    assert idempotent.status_code == 200, idempotent.text
    assert idempotent.json()["ingested"] == 0
