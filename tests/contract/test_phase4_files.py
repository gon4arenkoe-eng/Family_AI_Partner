from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_phase4_modules_exist():
    required = [
        "app/domains/goals/models.py",
        "app/domains/goals/hierarchy.py",
        "app/domains/goals/intent_engine.py",
        "app/domains/goals/planning_engine.py",
        "app/domains/goals/priority_engine.py",
        "app/domains/goals/deadline_engine.py",
        "app/domains/goals/commitment_engine.py",
        "app/domains/goals/anti_procrastination.py",
        "app/domains/goals/api.py",
        "app/migrations/versions/0004_phase4_goals_projects_tasks.py",
        "verify_phase4.ps1",
    ]
    for rel in required:
        assert (ROOT / rel).exists(), rel


def test_priority_engine_names_all_gate4_dimensions():
    text = (ROOT / "app/domains/goals/priority_engine.py").read_text(encoding="utf-8")
    for factor in (
        "goal_alignment",
        "deadline_urgency",
        "risk",
        "resource_fit",
        "dependency_readiness",
        "opportunity_cost",
    ):
        assert factor in text
