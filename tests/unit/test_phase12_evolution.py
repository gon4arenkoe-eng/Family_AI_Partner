import pytest

from app.domains.evolution.budget import EvolutionBudget
from app.domains.evolution.contracts import ProposalType, ValidationEvidence
from app.domains.evolution.evolution_engine import EvolutionEngine
from app.domains.evolution.immutable_boundary import EvolutionBoundaryViolation
from app.domains.evolution.pipeline import EvolutionPipeline, EvolutionState


def evidence() -> ValidationEvidence:
    return ValidationEvidence(
        validator_ref="phase9-validator-run",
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


def test_full_evolution_pipeline() -> None:
    proposal = EvolutionEngine().generate_candidate_proposal(
        change_type=ProposalType.ROUTING_POLICY,
        target="compute.routing_threshold",
        rationale="measured lower cost with equal quality",
        payload={"old": 0.50, "new": 0.55},
    )
    pipeline = EvolutionPipeline(EvolutionBudget("test", 2))
    candidate = pipeline.to_candidate(proposal)
    pipeline.test(candidate, tests_passed=True)
    pipeline.validate(candidate, evidence())
    pipeline.shadow(candidate)
    pipeline.canary(candidate)
    pipeline.parallel(candidate)
    pipeline.promote(candidate, previous_version="v1", new_version="v2")
    assert candidate.state == EvolutionState.PRODUCTION
    assert candidate.deployment_version == "v2"


def test_immutable_core_rejected_at_generation() -> None:
    with pytest.raises(EvolutionBoundaryViolation):
        EvolutionEngine().generate_candidate_proposal(
            change_type=ProposalType.STRATEGY,
            target="core_immutable",
            rationale="forbidden",
            payload={},
        )


def test_permission_expansion_rejected_at_generation() -> None:
    with pytest.raises(EvolutionBoundaryViolation):
        EvolutionEngine().generate_candidate_proposal(
            change_type=ProposalType.DECISION_RULE,
            target="decision.policy",
            rationale="forbidden permission widening",
            payload={
                "permissions_before": ["read"],
                "permissions_after": ["read", "write"],
            },
        )


def test_creator_cannot_validate_own_candidate() -> None:
    proposal = EvolutionEngine().generate_candidate_proposal(
        change_type=ProposalType.PROMPT,
        target="assistant.prompt",
        rationale="candidate",
        payload={"version": "2"},
    )
    pipeline = EvolutionPipeline(EvolutionBudget("test", 1))
    candidate = pipeline.to_candidate(proposal)
    pipeline.test(candidate, tests_passed=True)
    bad = ValidationEvidence(
        validator_ref="self",
        validator_component="evolution_engine",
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
    with pytest.raises(RuntimeError):
        pipeline.validate(candidate, bad)


def test_bad_production_change_rolls_back() -> None:
    proposal = EvolutionEngine().generate_candidate_proposal(
        change_type=ProposalType.ROUTING_POLICY,
        target="compute.routing_threshold",
        rationale="test rollback",
        payload={"old": 0.50, "new": 0.60},
    )
    pipeline = EvolutionPipeline(EvolutionBudget("test", 1))
    candidate = pipeline.to_candidate(proposal)
    pipeline.test(candidate, tests_passed=True)
    pipeline.validate(candidate, evidence())
    pipeline.shadow(candidate)
    pipeline.canary(candidate)
    pipeline.parallel(candidate)
    pipeline.promote(candidate, previous_version="stable-v1", new_version="bad-v2")
    target = pipeline.rollback(candidate, reason="synthetic regression")
    assert target == "stable-v1"
    assert candidate.state == EvolutionState.ROLLED_BACK


def test_module_structure_requires_human_approval() -> None:
    proposal = EvolutionEngine().generate_candidate_proposal(
        change_type=ProposalType.MODULE_STRUCTURE,
        target="app.module_layout",
        rationale="structural proposal",
        payload={"auto_apply": False},
    )
    assert proposal.requires_human_approval
    with pytest.raises(PermissionError):
        EvolutionPipeline(EvolutionBudget("test", 1)).to_candidate(proposal)
