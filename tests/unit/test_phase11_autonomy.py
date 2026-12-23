import pytest

from app.domains.autonomy.autonomy_matrix import DEFAULT_LEVELS, AutonomyMatrix
from app.domains.autonomy.autonomy_score import ReliabilityProfile, compute_score
from app.domains.autonomy.blast_radius import BlastRadius
from app.domains.autonomy.controller import AutonomyController
from app.domains.autonomy.decision import AutonomyEffect
from app.domains.autonomy.escalation import EscalationEvidence, apply_decay, try_escalate
from app.domains.autonomy.levels import AutonomyLevel


def test_canonical_matrix_defaults() -> None:
    assert DEFAULT_LEVELS == {
        "search": AutonomyLevel.CONDITIONAL,
        "task_organization": AutonomyLevel.CONDITIONAL,
        "calendar": AutonomyLevel.CONDITIONAL,
        "reminders": AutonomyLevel.HIGH,
        "purchases": AutonomyLevel.SUPERVISED,
        "communications": AutonomyLevel.ASSISTED,
        "financial_analysis": AutonomyLevel.SUPERVISED,
        "financial_transaction": AutonomyLevel.MANUAL,
        "governance": AutonomyLevel.BLOCKED,
        "immutable_core": AutonomyLevel.BLOCKED,
    }


def test_a2_to_a3_escalation_requires_validated_evidence() -> None:
    matrix = AutonomyMatrix()
    profile = ReliabilityProfile(success_count=100, failure_count=0, override_count=0)
    evidence = EscalationEvidence(True, True, True, "validator-phase9")
    assert try_escalate(matrix, "purchases", profile, evidence)
    assert matrix.level("purchases") == AutonomyLevel.CONDITIONAL


def test_incident_causes_immediate_decay() -> None:
    matrix = AutonomyMatrix()
    assert matrix.level("reminders") == AutonomyLevel.HIGH
    new_level = apply_decay(matrix, "reminders", severity="high")
    assert new_level == AutonomyLevel.SUPERVISED


def test_governance_and_immutable_core_cannot_be_raised() -> None:
    matrix = AutonomyMatrix()
    for domain in ("governance", "immutable_core"):
        with pytest.raises(PermissionError):
            matrix.set_level(domain, AutonomyLevel.HIGH, reason="test", validated=True)
        assert matrix.level(domain) == AutonomyLevel.BLOCKED


def test_blast_radius_requires_confirmation_even_at_a4() -> None:
    matrix = AutonomyMatrix()
    score = compute_score(ReliabilityProfile(success_count=1000, failure_count=0, override_count=0))
    decision = AutonomyController(matrix).check(
        domain="reminders",
        action_ref="a1",
        score=score,
        risk=0.1,
        reversibility=1.0,
        confidence=0.99,
        blast_radius=BlastRadius(objects_affected=10000),
    )
    assert decision.effect == AutonomyEffect.CONFIRM
    assert decision.confirmation_required


def test_emergency_collapses_autonomy() -> None:
    matrix = AutonomyMatrix()
    score = compute_score(ReliabilityProfile(success_count=1000, failure_count=0, override_count=0))
    decision = AutonomyController(matrix).check(
        domain="reminders",
        action_ref="a2",
        score=score,
        risk=0.1,
        reversibility=1.0,
        confidence=0.99,
        blast_radius=BlastRadius(),
        emergency_active=True,
    )
    assert decision.level == AutonomyLevel.MANUAL
    assert decision.effect == AutonomyEffect.ASK


def test_child_requires_parent_confirmation() -> None:
    matrix = AutonomyMatrix()
    score = compute_score(ReliabilityProfile(success_count=1000, failure_count=0, override_count=0))
    decision = AutonomyController(matrix).check(
        domain="calendar",
        action_ref="a3",
        score=score,
        risk=0.1,
        reversibility=1.0,
        confidence=0.99,
        blast_radius=BlastRadius(),
        actor_role="child",
    )
    assert decision.effect == AutonomyEffect.CONFIRM
    assert decision.confirmation_strength == "parent"
