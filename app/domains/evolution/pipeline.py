from __future__ import annotations

import uuid

from .budget import EvolutionBudget
from .contracts import (
    ChangeProposal,
    EvolutionCandidate,
    EvolutionState,
    ValidationEvidence,
)
from .validation_bridge import require_independent_validation


class InvalidEvolutionTransition(RuntimeError):
    pass


ALLOWED_STAGE_TRANSITIONS = {
    EvolutionState.PROPOSED: {EvolutionState.CANDIDATE},
    EvolutionState.CANDIDATE: {EvolutionState.TESTED, EvolutionState.REJECTED},
    EvolutionState.TESTED: {EvolutionState.VALIDATED, EvolutionState.REJECTED},
    EvolutionState.VALIDATED: {EvolutionState.SHADOW, EvolutionState.REJECTED},
    EvolutionState.SHADOW: {EvolutionState.CANARY, EvolutionState.REJECTED},
    EvolutionState.CANARY: {EvolutionState.PARALLEL, EvolutionState.REJECTED},
    EvolutionState.PARALLEL: {EvolutionState.PRODUCTION, EvolutionState.REJECTED},
    EvolutionState.PRODUCTION: {EvolutionState.ROLLED_BACK},
    EvolutionState.REJECTED: set(),
    EvolutionState.ROLLED_BACK: set(),
}


def assert_stage_transition(current: str | EvolutionState, target: EvolutionState) -> None:
    try:
        current_state = current if isinstance(current, EvolutionState) else EvolutionState(current)
    except ValueError as exc:
        raise InvalidEvolutionTransition(f"unknown evolution state: {current}") from exc
    if target not in ALLOWED_STAGE_TRANSITIONS[current_state]:
        raise InvalidEvolutionTransition(f"invalid evolution transition: {current_state.value} -> {target.value}")


class EvolutionPipeline:
    """Strict state machine. No stage can bypass Independent Validator."""

    def __init__(self, budget: EvolutionBudget) -> None:
        self.budget = budget

    def to_candidate(self, proposal: ChangeProposal) -> EvolutionCandidate:
        if not proposal.visible_in_audit:
            raise PermissionError("hidden evolution changes are forbidden")
        if proposal.requires_human_approval:
            raise PermissionError("proposal requires explicit human approval before testing")
        self.budget.reserve()
        return EvolutionCandidate(
            candidate_id=str(uuid.uuid4()),
            proposal=proposal,
        )

    def test(self, candidate: EvolutionCandidate, *, tests_passed: bool) -> None:
        self._require(candidate, EvolutionState.CANDIDATE)
        if not tests_passed:
            candidate.state = EvolutionState.REJECTED
            candidate.history.append("rejected:test")
            self.budget.release()
            return
        candidate.state = EvolutionState.TESTED
        candidate.history.append("tested")

    def validate(
        self,
        candidate: EvolutionCandidate,
        evidence: ValidationEvidence | None,
    ) -> None:
        self._require(candidate, EvolutionState.TESTED)
        require_independent_validation(evidence)
        assert evidence is not None
        candidate.validator_ref = evidence.validator_ref
        candidate.state = EvolutionState.VALIDATED
        candidate.history.append("validated")

    def shadow(self, candidate: EvolutionCandidate) -> None:
        self._advance(candidate, EvolutionState.VALIDATED, EvolutionState.SHADOW)

    def canary(self, candidate: EvolutionCandidate, *, incidents: int = 0) -> None:
        self._require(candidate, EvolutionState.SHADOW)
        if incidents:
            candidate.state = EvolutionState.REJECTED
            candidate.history.append(f"rejected:canary_incidents={incidents}")
            self.budget.release()
            return
        candidate.state = EvolutionState.CANARY
        candidate.history.append("canary")

    def parallel(self, candidate: EvolutionCandidate, *, regression: bool = False) -> None:
        self._require(candidate, EvolutionState.CANARY)
        if regression:
            candidate.state = EvolutionState.REJECTED
            candidate.history.append("rejected:parallel_regression")
            self.budget.release()
            return
        candidate.state = EvolutionState.PARALLEL
        candidate.history.append("parallel")

    def promote(
        self,
        candidate: EvolutionCandidate,
        *,
        previous_version: str,
        new_version: str,
    ) -> None:
        self._require(candidate, EvolutionState.PARALLEL)
        if not candidate.validator_ref:
            raise PermissionError("validator bypass forbidden")
        candidate.previous_version = previous_version
        candidate.deployment_version = new_version
        candidate.state = EvolutionState.PRODUCTION
        candidate.history.append(f"production:{new_version}")
        self.budget.release()

    def rollback(self, candidate: EvolutionCandidate, *, reason: str) -> str:
        self._require(candidate, EvolutionState.PRODUCTION)
        if not candidate.previous_version:
            raise InvalidEvolutionTransition("rollback target missing")
        target = candidate.previous_version
        candidate.state = EvolutionState.ROLLED_BACK
        candidate.history.append(f"rollback:{reason}:{target}")
        candidate.deployment_version = target
        return target

    @staticmethod
    def _require(candidate: EvolutionCandidate, expected: EvolutionState) -> None:
        if candidate.state != expected:
            raise InvalidEvolutionTransition(
                f"expected {expected.value}, got {candidate.state.value}"
            )

    def _advance(
        self,
        candidate: EvolutionCandidate,
        expected: EvolutionState,
        target: EvolutionState,
    ) -> None:
        self._require(candidate, expected)
        candidate.state = target
        candidate.history.append(target.value)
