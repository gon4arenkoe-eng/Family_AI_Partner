from pathlib import Path


def test_phase2r_required_files_exist():
    required = [
        "app/domains/identity/auth.py",
        "app/domains/identity/auth_api.py",
        "app/domains/governance/confirmation.py",
        "app/core/security/device_signing.py",
        "apps/device_agent/signing.py",
        "app/migrations/versions/0017_phase2r_security_repair.py",
        "verify_phase2r.ps1",
    ]
    for item in required:
        assert Path(item).exists(), item
