from app.domains.governance.models import GovernanceEffect
from app.domains.governance.policy_engine import decide
from app.domains.governance.risk_engine import RiskLevel, assess
from app.domains.governance.safety_controller import requires_parental_confirmation
from app.domains.identity.models import Role


def test_risk_engine_independent_classification():
    risk = assess("transfer", "financial", False)
    assert risk.level is RiskLevel.CRITICAL


def test_permission_and_consent_are_both_required():
    decision, _, _ = decide(Role.OWNER, "read_private", RiskLevel.LOW, True, False)
    assert decision is GovernanceEffect.DENY


def test_child_safety_requires_confirmation():
    assert requires_parental_confirmation(Role.CHILD, "financial")
    decision, _, _ = decide(Role.CHILD, "financial", RiskLevel.LOW, True, True)
    assert decision is GovernanceEffect.REQUIRE_CONFIRMATION


def test_default_deny_without_permission():
    decision, _, _ = decide(Role.ADULT, "read", RiskLevel.LOW, False, True)
    assert decision is GovernanceEffect.DENY
