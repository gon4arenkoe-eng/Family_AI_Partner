from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, ClassVar

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.base import Base


class EvolutionProposalRecord(Base):
    __tablename__ = "evolution_proposals"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint(
            "state IN ('proposed','candidate','tested','validated','shadow','canary','parallel','production','rejected','rolled_back')",
            name="ck_evolution_proposal_state",
        ),
        UniqueConstraint("linked_candidate_id", name="uq_evolution_proposal_candidate"),
        {"schema": "evolution"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=True, index=True
    )
    proposed_change_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    generated_by: Mapped[str] = mapped_column(String(128), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    requires_human_approval: Mapped[bool] = mapped_column(nullable=False, default=False)
    visible_in_audit: Mapped[bool] = mapped_column(nullable=False, default=True)
    linked_candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("validation.change_candidates.id")
    )
    human_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    human_approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=True
    )
    priority_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="proposed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class EvolutionAuditEventRecord(Base):
    __tablename__ = "evolution_audit_events"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "evolution"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    proposal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evolution.evolution_proposals.id"), nullable=False, index=True
    )
    candidate_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    from_state: Mapped[str | None] = mapped_column(String(32))
    to_state: Mapped[str] = mapped_column(String(32), nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class EvolutionBudgetRecord(Base):
    __tablename__ = "evolution_budget"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint(
            "max_concurrent_candidates > 0 AND used >= 0 AND used <= max_concurrent_candidates",
            name="ck_evolution_budget_usage",
        ),
        {"schema": "evolution"},
    )

    period: Mapped[str] = mapped_column(String(64), primary_key=True)
    max_concurrent_candidates: Mapped[int] = mapped_column(Integer, nullable=False)
    used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
