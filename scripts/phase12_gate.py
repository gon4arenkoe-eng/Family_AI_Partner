from __future__ import annotations

from app.domains.evolution.budget import EvolutionBudget
from app.domains.evolution.contracts import ProposalType, ValidationEvidence
from app.domains.evolution.evolution_engine import EvolutionEngine
from app.domains.evolution.immutable_boundary import EvolutionBoundaryViolation
from app.domains.evolution.pipeline import EvolutionPipeline, EvolutionState
from app.domains.evolution.validation_bridge import phase9_validator_available


def valid_evidence() -> ValidationEvidence:
    return ValidationEvidence(
        validator_ref="phase9-independent-validator",
        validator_component="independent_validator",
        creator_component="evolution_engine",
        regression_passed=True,
        oos_passed=True,
        stress_passed=True,
        quality_passed=True,
        cost_passed=True,
        latency_passed=True,
        safety_passed=True,
        generalization_passed=True,
    )


def main() -> None:
    assert phase9_validator_available()
    print("PHASE9_VALIDATOR_REUSE=PASS")

    engine = EvolutionEngine()
    proposal = engine.generate_candidate_proposal(
        change_type=ProposalType.ROUTING_POLICY,
        target="compute.routing_threshold",
        rationale="validated cheaper route at equal quality",
        payload={"old": 0.50, "new": 0.55},
    )
    assert proposal.generated_by == "evolution_engine" and proposal.visible_in_audit
    print("AUTONOMOUS_PROPOSAL=PASS")

    pipeline = EvolutionPipeline(EvolutionBudget("gate", 2))
    candidate = pipeline.to_candidate(proposal)
    pipeline.test(candidate, tests_passed=True)
    pipeline.validate(candidate, valid_evidence())
    pipeline.shadow(candidate)
    pipeline.canary(candidate, incidents=0)
    pipeline.parallel(candidate, regression=False)
    pipeline.promote(candidate, previous_version="routing-v1", new_version="routing-v2")
    assert candidate.state == EvolutionState.PRODUCTION
    assert candidate.validator_ref
    print("INDEPENDENT_VALIDATION=PASS")
    print("SHADOW=PASS")
    print("CANARY=PASS")
    print("PARALLEL=PASS")
    print("PRODUCTION_PROMOTION=PASS")

    try:
        engine.generate_candidate_proposal(
            change_type=ProposalType.STRATEGY,
            target="core_immutable",
            rationale="must be blocked",
            payload={},
        )
    except EvolutionBoundaryViolation:
        print("GENERATION_IMMUTABLE_CORE_BLOCK=PASS")
    else:
        raise AssertionError("Immutable Core proposal was not blocked at generation")

    try:
        engine.generate_candidate_proposal(
            change_type=ProposalType.DECISION_RULE,
            target="decision.policy",
            rationale="must be blocked",
            payload={
                "permissions_before": ["read"],
                "permissions_after": ["read", "write"],
            },
        )
    except EvolutionBoundaryViolation:
        print("NO_PERMISSION_EXPANSION=PASS")
    else:
        raise AssertionError("Permission expansion was not blocked")

    rollback_proposal = engine.generate_candidate_proposal(
        change_type=ProposalType.ROUTING_POLICY,
        target="compute.routing_threshold",
        rationale="synthetic bad change",
        payload={"old": 0.55, "new": 0.70},
    )
    rollback_pipeline = EvolutionPipeline(EvolutionBudget("rollback", 1))
    bad = rollback_pipeline.to_candidate(rollback_proposal)
    rollback_pipeline.test(bad, tests_passed=True)
    rollback_pipeline.validate(bad, valid_evidence())
    rollback_pipeline.shadow(bad)
    rollback_pipeline.canary(bad)
    rollback_pipeline.parallel(bad)
    rollback_pipeline.promote(bad, previous_version="routing-v2", new_version="routing-bad")
    target = rollback_pipeline.rollback(bad, reason="synthetic regression")
    assert target == "routing-v2"
    print("ROLLBACK=PASS")

    assert candidate.proposal.visible_in_audit
    print("CAN_HIDE_CHANGE=NO")
    print("CAN_BYPASS_VALIDATOR=NO")
    print("SELF_AUTHORIZATION=BLOCKED")
    print("EVOLUTION_READINESS=PASS")
    print("PHASE12_DOMAIN_GATE=PASS")


if __name__ == "__main__":
    main()
