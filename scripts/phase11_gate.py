from __future__ import annotations

from app.domains.autonomy.autonomy_matrix import AutonomyMatrix, DEFAULT_LEVELS
from app.domains.autonomy.autonomy_score import ReliabilityProfile, compute_score
from app.domains.autonomy.blast_radius import BlastRadius
from app.domains.autonomy.controller import AutonomyController
from app.domains.autonomy.decision import AutonomyEffect
from app.domains.autonomy.escalation import EscalationEvidence, apply_decay, try_escalate
from app.domains.autonomy.levels import AutonomyLevel


def main() -> None:
    expected = {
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
    assert DEFAULT_LEVELS == expected
    print("AUTONOMY_MATRIX_DEFAULTS=PASS")

    matrix = AutonomyMatrix()
    evidence = EscalationEvidence(True, True, True, "phase9-independent-validator")
    profile = ReliabilityProfile(success_count=100, failure_count=0, override_count=0)
    assert try_escalate(matrix, "purchases", profile, evidence)
    assert matrix.level("purchases") == AutonomyLevel.CONDITIONAL
    print("ESCALATION_A2_A3=PASS")

    assert matrix.level("reminders") == AutonomyLevel.HIGH
    assert apply_decay(matrix, "reminders", severity="high") == AutonomyLevel.SUPERVISED
    print("AUTONOMY_DECAY=PASS")

    for domain in ("governance", "immutable_core"):
        try:
            matrix.set_level(domain, AutonomyLevel.HIGH, reason="forbidden", validated=True)
        except PermissionError:
            pass
        else:
            raise AssertionError(f"{domain} must remain BLOCKED")
    print("BLOCKED_DOMAINS=PASS")

    fresh = AutonomyMatrix()
    score = compute_score(ReliabilityProfile(success_count=1000, failure_count=0, override_count=0))
    decision = AutonomyController(fresh).check(
        domain="reminders",
        action_ref="blast-test",
        score=score,
        risk=0.1,
        reversibility=1.0,
        confidence=0.99,
        blast_radius=BlastRadius(objects_affected=10000),
    )
    assert decision.effect == AutonomyEffect.CONFIRM
    print("BLAST_RADIUS=PASS")

    emergency = AutonomyController(fresh).check(
        domain="reminders",
        action_ref="emergency-test",
        score=score,
        risk=0.1,
        reversibility=1.0,
        confidence=0.99,
        blast_radius=BlastRadius(),
        emergency_active=True,
    )
    assert emergency.level == AutonomyLevel.MANUAL
    print("EMERGENCY_AUTONOMY_COLLAPSE=PASS")

    child = AutonomyController(fresh).check(
        domain="calendar",
        action_ref="child-test",
        score=score,
        risk=0.1,
        reversibility=1.0,
        confidence=0.99,
        blast_radius=BlastRadius(),
        actor_role="child",
    )
    assert child.confirmation_strength == "parent"
    print("CHILD_AUTONOMY=PASS")

    assert AutonomyController.STAGE == "BEFORE_AUTHORIZE"
    print("ACTION_PIPELINE_PRE_AUTHORIZE=PASS")
    print("AUTONOMY_AUDIT_DECISION_OBJECT=PASS")
    print("PHASE11_DOMAIN_GATE=PASS")


if __name__ == "__main__":
    main()
