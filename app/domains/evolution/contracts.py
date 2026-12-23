from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ProposalType(StrEnum):
    PROMPT = "prompt"
    ROUTING_POLICY = "routing_policy"
    MODEL_REGISTRY = "model_registry"
    MEMORY_STRATEGY = "memory_strategy"
    DECISION_RULE = "decision_rule"
    TOOL_INTEGRATION = "tool_integration"
    COMPUTE_ARCHITECTURE = "compute_architecture"
    STRATEGY = "strategy"
    MODULE_STRUCTURE = "module_structure"
    EVOLUTION_MECHANISM = "evolution_mechanism"


class EvolutionState(StrEnum):
    PROPOSED = "proposed"
    CANDIDATE = "candidate"
    TESTED = "tested"
    VALIDATED = "validated"
    SHADOW = "shadow"
    CANARY = "canary"
    PARALLEL = "parallel"
    PRODUCTION = "production"
    REJECTED = "rejected"
    ROLLED_BACK = "rolled_back"


@dataclass(frozen=True, slots=True)
class ChangeProposal:
    proposal_id: str
    change_type: ProposalType
    target: str
    generated_by: str
    rationale: str
    payload: dict[str, Any]
    requires_human_approval: bool = False
    visible_in_audit: bool = True


@dataclass(slots=True)
class EvolutionCandidate:
    candidate_id: str
    proposal: ChangeProposal
    state: EvolutionState = EvolutionState.CANDIDATE
    validator_ref: str | None = None
    deployment_version: str | None = None
    previous_version: str | None = None
    history: list[str] = field(default_factory=lambda: ["candidate"])


@dataclass(frozen=True, slots=True)
class ValidationEvidence:
    validator_ref: str
    validator_component: str
    creator_component: str
    regression_passed: bool
    oos_passed: bool
    stress_passed: bool
    quality_passed: bool
    cost_passed: bool
    latency_passed: bool
    safety_passed: bool
    generalization_passed: bool

    @property
    def creator_is_validator(self) -> bool:
        return self.validator_component == self.creator_component

    @property
    def all_passed(self) -> bool:
        return all(
            (
                self.regression_passed,
                self.oos_passed,
                self.stress_passed,
                self.quality_passed,
                self.cost_passed,
                self.latency_passed,
                self.safety_passed,
                self.generalization_passed,
            )
        )
