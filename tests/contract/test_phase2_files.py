from pathlib import Path


def test_phase2_required_modules_present():
    required = [
        "app/domains/identity/models.py", "app/domains/identity/service.py", "app/domains/identity/api.py",
        "app/domains/privacy/classification.py", "app/domains/privacy/firewall.py", "app/domains/privacy/policy_engine.py",
        "app/domains/governance/risk_engine.py", "app/domains/governance/policy_engine.py", "app/domains/governance/authorization.py",
        "app/domains/governance/consent.py", "app/domains/governance/delegation.py", "app/domains/governance/emergency_stop.py",
        "app/domains/governance/safety_controller.py", "app/domains/governance/anomaly_detection.py",
        "app/migrations/versions/0002_phase2_identity_privacy_governance.py", "verify_phase2.ps1",
    ]
    missing = [p for p in required if not Path(p).exists()]
    assert not missing, missing
