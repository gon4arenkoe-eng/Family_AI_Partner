from pathlib import Path

REQUIRED = [
    "app/domains/validation/__init__.py",
    "app/domains/validation/api.py",
    "app/domains/validation/models.py",
    "app/domains/validation/validator.py",
    "app/domains/validation/boundary.py",
    "app/domains/validation/deployment_manager.py",
    "app/migrations/versions/0010_phase9_independent_validation.py",
    "tests/unit/test_phase9_validation.py",
    "tests/integration/test_live_phase9.py",
    "tests/integration/check_phase9_db.py",
    "verify_phase9.ps1",
]


def test_phase9_modules_exist():
    for item in REQUIRED:
        assert Path(item).exists(), item
