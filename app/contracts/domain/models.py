from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ImmutableModel(BaseModel):
    model_config = ConfigDict(frozen=True)


class MemoryObject(BaseModel):
    id: UUID
    type: str
    owner_id: UUID
    privacy_domain: str
    content: Any | None = None
    content_ref: str | None = None
    knowledge_type: Literal[
        "fact",
        "inference",
        "hypothesis",
        "assumption",
        "unknown",
    ]
    source: str
    source_refs: list[str] = Field(default_factory=list)
    provenance: dict[str, Any]
    confidence: float = Field(ge=0.0, le=1.0)
    importance: float = Field(default=0.5, ge=0.0, le=1.0)
    created_at: datetime
    observed_at: datetime | None = None
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    status: str
    version: int = Field(ge=1)
    derived_from: list[UUID] = Field(default_factory=list)
    retention_policy: str
    sensitivity: Literal["P0", "P1", "P2", "P3", "P4", "P5"]


class DecisionRecord(ImmutableModel):
    id: UUID
    actor: Literal["ai", "human", "joint"]
    member_id: UUID
    context_ref: str
    goal_refs: list[str] = Field(default_factory=list)
    project_refs: list[str] = Field(default_factory=list)
    facts: list[Any] = Field(default_factory=list)
    unknowns: list[Any] = Field(default_factory=list)
    alternatives: list[Any] = Field(default_factory=list)
    selected_option: Any
    expected_result: Any
    expected_risk: Any
    epistemic_confidence: float = Field(ge=0.0, le=1.0)
    expected_success_probability: float = Field(ge=0.0, le=1.0)
    key_uncertainty: str | None = None
    fallback_option: Any | None = None
    user_override: bool = False
    actual_result: Any | None = None
    deviation: Any | None = None
    created_at: datetime


class RiskAssessment(ImmutableModel):
    id: UUID
    action_ref: str | None = None
    decision_ref: str | None = None
    risk_categories: list[str]
    probability: float = Field(ge=0.0, le=1.0)
    impact: float = Field(ge=0.0)
    irreversibility: float = Field(ge=0.0, le=1.0)
    financial_exposure: float = Field(ge=0.0)
    family_impact: float = Field(ge=0.0)
    uncertainty: float = Field(ge=0.0, le=1.0)
    blast_radius: str
    risk_level: Literal["low", "medium", "high", "critical"]
    created_at: datetime
    model_version: str | None = None
    policy_version: str | None = None


class GovernanceDecision(ImmutableModel):
    id: UUID
    action_ref: str
    actor_id: UUID
    decision: Literal["allow", "deny", "require_confirmation"]
    policy_refs: list[str] = Field(default_factory=list)
    risk_ref: UUID
    consent_refs: list[UUID] = Field(default_factory=list)
    permission_refs: list[UUID] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    confirmation_strength: str | None = None
    created_at: datetime
    supersedes: UUID | None = None


class ActionRecord(ImmutableModel):
    id: UUID
    plan_id: UUID
    decision_ref: UUID
    tool_id: str
    action_type: str
    preconditions: list[Any] = Field(default_factory=list)
    postconditions: list[Any] = Field(default_factory=list)
    status: Literal[
        "planned",
        "validated",
        "awaiting_confirmation",
        "authorized",
        "executing",
        "verifying",
        "completed",
        "failed",
        "quarantined",
    ]
    risk_assessment_ref: UUID
    governance_decision_ref: UUID
    idempotency_key: str
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result: Any | None = None
    verification_result: Any | None = None
    error_ref: str | None = None


class AuditEntry(ImmutableModel):
    id: UUID
    correlation_id: UUID
    timestamp: datetime
    actor_id: UUID | None = None
    agent_version: str
    action_type: str
    entity_ref: str | None = None
    input_hash: str
    policy_refs: list[str] = Field(default_factory=list)
    risk_ref: str | None = None
    decision_ref: str | None = None
    result_summary: Any | None = None
    previous_hash: str | None = None
