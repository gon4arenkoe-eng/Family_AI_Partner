import uuid
from datetime import datetime
from typing import ClassVar

from sqlalchemy import JSON, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.base import Base


class DecisionRecord(Base):
    __tablename__ = "decision_records"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_decision_confidence"),
        CheckConstraint("significance >= 0 AND significance <= 1", name="ck_decision_significance"),
        {"schema": "decision"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True
    )
    context_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    context_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    facts_json: Mapped[list] = mapped_column(JSON, nullable=False)
    options_json: Mapped[list] = mapped_column(JSON, nullable=False)
    chosen_option: Mapped[str] = mapped_column(String(255), nullable=False)
    reasoning_summary: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    significance: Mapped[float] = mapped_column(Float, nullable=False)
    key_uncertainty: Mapped[str] = mapped_column(Text, nullable=False)
    fallback_option: Mapped[str] = mapped_column(String(255), nullable=False)
    actor: Mapped[str] = mapped_column(String(20), nullable=False, default="ai")
    action_selection: Mapped[str] = mapped_column(String(40), nullable=False, default="act")
    wait_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    objective_weights_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    evaluation_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    temporal_context_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Unknown(Base):
    __tablename__ = "unknowns"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("importance >= 0 AND importance <= 1", name="ck_unknown_importance"),
        {"schema": "decision"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    decision_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("decision.decision_records.id"),
        nullable=False,
        index=True,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    importance: Mapped[float] = mapped_column(Float, nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(40), nullable=False, default="open")
    value_of_information: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)


class DecisionOverride(Base):
    __tablename__ = "decision_overrides"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "decision"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    decision_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("decision.decision_records.id"),
        nullable=False,
        index=True,
    )
    member_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True
    )
    original_recommendation: Mapped[str] = mapped_column(String(255), nullable=False)
    user_choice: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    actual_outcome_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class UserExpertiseModel(Base):
    __tablename__ = "user_expertise_model"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("expertise_level >= 0 AND expertise_level <= 1", name="ck_expertise_level"),
        {"schema": "decision"},
    )

    member_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), primary_key=True
    )
    domain: Mapped[str] = mapped_column(String(120), primary_key=True)
    expertise_level: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    updated_from_overrides_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class AttentionQueueItem(Base):
    __tablename__ = "attention_queue"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "decision"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True
    )
    event_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False)
    interruption_mode: Mapped[str] = mapped_column(String(30), nullable=False)
    attention_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.1)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="queued")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SessionState(Base):
    __tablename__ = "session_state"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "decision"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    member_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True
    )
    state_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
