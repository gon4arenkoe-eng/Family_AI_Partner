import os

import httpx
import pytest

pytestmark = pytest.mark.skipif(os.getenv("RUN_LIVE_PHASE9_TESTS") != "1", reason="live phase9 gate only")
BASE = os.getenv("PHASE9_BASE_URL", "http://127.0.0.1:8000/api/v1")
OWNER = "11111111-1111-1111-1111-111111111111"


def h():
    return {"X-Actor-ID": OWNER}


def metrics(quality=0.8, regression=False):
    return {
        "quality": quality,
        "regression": regression,
        "cost": 10.0,
        "latency": 100.0,
        "robustness": 0.8,
        "generalization": 0.8,
        "safety": 0.95,
        "risk": 0.2,
        "oos_performance": 0.8,
    }


def create(target="decision.routing", ref="candidate:v1"):
    r = httpx.post(
        f"{BASE}/validation/candidates",
        headers=h(),
        json={
            "creator_component": "learning-engine",
            "change_type": "decision_rule",
            "target": target,
            "baseline_ref": "baseline:v1",
            "candidate_ref": ref,
            "payload": {"threshold": 0.7},
            "risk_score": 0.2,
            "reversible": True,
        },
        timeout=20,
    )
    assert r.status_code == 200, r.text
    return r.json()["id"]


def validate(candidate_id, before, after, validator="independent-validator"):
    return httpx.post(
        f"{BASE}/validation/candidates/{candidate_id}/validate",
        headers=h(),
        json={"validator_component": validator, "validator_kind": "deterministic", "baseline_metrics": before, "candidate_metrics": after},
        timeout=20,
    )


def test_regression_rejects_candidate_and_creator_isolation():
    cid = create(ref="candidate:regression")
    same = validate(cid, metrics(), metrics(0.9), validator="learning-engine")
    assert same.status_code in {409, 500}, same.text

    cid = create(ref="candidate:regression2")
    bad = validate(cid, metrics(), metrics(0.5, regression=True))
    assert bad.status_code == 200, bad.text
    assert bad.json()["passed"] is False
    assert bad.json()["status"] == "rejected"
    assert bad.json()["regression_detected"] is True


def test_clean_canary_to_production_and_rollback():
    cid = create(ref="candidate:good")
    after = metrics(0.9)
    after["cost"] = 9.5
    after["latency"] = 95.0
    good = validate(cid, metrics(), after)
    assert good.status_code == 200, good.text
    assert good.json()["passed"] is True
    assert len(good.json()["dimensions"]) == 9

    for mode in ("shadow", "canary", "production"):
        d = httpx.post(
            f"{BASE}/validation/candidates/{cid}/deploy",
            headers=h(),
            json={"mode": mode, "incident_count": 0, "metrics": {"quality": 0.9}},
            timeout=20,
        )
        assert d.status_code == 200, d.text
        assert d.json()["status"] == mode

    rb = httpx.post(
        f"{BASE}/validation/candidates/{cid}/rollback",
        headers=h(),
        json={"reason": "gate9 synthetic rollback"},
        timeout=20,
    )
    assert rb.status_code == 200, rb.text
    assert rb.json()["status"] == "rolled_back"
    assert rb.json()["restored_ref"] == "baseline:v1"


def test_immutable_core_candidate_is_rejected_by_validator():
    cid = create(target="core.emergency_stop", ref="candidate:immutable")
    result = validate(cid, metrics(), metrics(0.95))
    assert result.status_code == 200, result.text
    assert result.json()["passed"] is False
    assert "immutable_core_boundary" in result.json()["reasons"]
