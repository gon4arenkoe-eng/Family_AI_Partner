from pathlib import Path


def test_immutable_core_declares_no_app_update_delete():
    text = Path("docs/architecture/IMMUTABLE_CORE.md").read_text(encoding="utf-8")
    assert "app_runtime" in text
    assert "MUST NOT UPDATE/DELETE" in text
    assert "core_immutable" in text


def test_governance_defaults_to_deny():
    text = Path("docs/architecture/GOVERNANCE_BOUNDARY.md").read_text(encoding="utf-8")
    assert "Default decision" in text
    assert "DENY" in text
