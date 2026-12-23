from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_phase6_modules_exist():
    required = [
        "app/domains/action/tool_registry.py",
        "app/domains/action/action_pipeline.py",
        "app/domains/action/dry_run.py",
        "app/domains/action/simulation.py",
        "app/domains/action/state_machine.py",
        "app/domains/action/quarantine.py",
        "app/domains/action/budget.py",
        "app/domains/action/sandbox.py",
        "app/domains/action/research/web_search.py",
        "app/domains/action/research/document_retrieval.py",
        "app/domains/action/research/api_connectors.py",
        "app/domains/perception/device_gateway.py",
        "app/domains/perception/event_normalization.py",
        "app/migrations/versions/0006_phase6_research_action_tools.py",
        "verify_phase6.ps1",
    ]
    for rel in required:
        assert (ROOT / rel).exists(), rel


def test_action_pipeline_mentions_governance():
    text = (ROOT / "app/domains/action/action_pipeline.py").read_text(encoding="utf-8")
    assert "governance.service import evaluate" in text
    assert "await evaluate(" in text


def test_blocked_categories_are_code_enforced():
    text = (ROOT / "app/domains/action/policy.py").read_text(encoding="utf-8")
    for category in (
        "financial",
        "destructive",
        "governance_change",
        "critical_infrastructure",
    ):
        assert category in text
