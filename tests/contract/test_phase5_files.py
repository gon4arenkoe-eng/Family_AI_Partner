from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_phase5_modules_exist():
    required = [
        "app/domains/decision/core.py",
        "app/domains/decision/context_assembly.py",
        "app/domains/decision/reasoning.py",
        "app/domains/decision/decision_engine.py",
        "app/domains/decision/decision_record.py",
        "app/domains/decision/option_engine.py",
        "app/domains/decision/self_reflection.py",
        "app/domains/decision/action_selection.py",
        "app/domains/decision/event_driven.py",
        "app/domains/decision/uncertainty.py",
        "app/domains/decision/override.py",
        "app/domains/decision/api.py",
        "app/migrations/versions/0005_phase5_decision_intelligence.py",
        "verify_phase5.ps1",
    ]
    for rel in required:
        assert (ROOT / rel).exists(), rel


def test_immutable_record_is_enforced_in_migration():
    text = (
        ROOT / "app/migrations/versions/0005_phase5_decision_intelligence.py"
    ).read_text(encoding="utf-8")
    assert "decision_records_immutable" in text
    assert "BEFORE UPDATE OR DELETE" in text
