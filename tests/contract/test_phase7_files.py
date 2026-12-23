from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_phase7_modules_exist():
    required = [
        "app/domains/family_state/models.py",
        "app/domains/family_state/engine.py",
        "app/domains/family_state/service.py",
        "app/domains/family_state/api.py",
        "app/migrations/versions/0008_phase7_family_state_relationships.py",
        "tests/integration/test_live_phase7.py",
        "tests/integration/check_phase7_db.py",
        "verify_phase7.ps1",
    ]
    for rel in required:
        assert (ROOT / rel).exists(), rel


def test_family_state_is_projection_not_source_of_truth():
    text = (ROOT / "app/domains/family_state/engine.py").read_text(encoding="utf-8")
    assert "Persist only actor-neutral/safe aggregate" in text
    assert "current_context_json" in text
    assert "may_read" in text


def test_no_mind_reading_contract():
    text = (ROOT / "app/domains/family_state/engine.py").read_text(encoding="utf-8")
    assert '"explicit", "observable", "historical_pattern"' in text
    assert '"relationship_inference_policy": "no_mind_reading"' in text
