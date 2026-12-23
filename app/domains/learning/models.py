import uuid
from datetime import datetime
from typing import ClassVar

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.base import Base


class ExpectedVsActual(Base):
    __tablename__ = "expected_vs_actual"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("deviation_score >= 0 AND deviation_score <= 1", name="ck_learning_deviation"),
        {"schema": "learning"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True)
    capability: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    decision_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    action_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    expected_outcome_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    actual_outcome_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    deviation_score: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class LearningError(Base):
    __tablename__ = "errors"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("severity >= 0 AND severity <= 1", name="ck_learning_error_severity"),
        {"schema": "learning"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True)
    expected_vs_actual_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("learning.expected_vs_actual.id"), nullable=False, index=True)
    source_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    root_cause_hypothesis: Mapped[str] = mapped_column(Text, nullable=False)
    required_question: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Hypothesis(Base):
    __tablename__ = "hypotheses"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("status IN ('proposed','testing','validated','rejected')", name="ck_learning_hypothesis_status"),
        CheckConstraint("uncertainty >= 0 AND uncertainty <= 1", name="ck_learning_hypothesis_uncertainty"),
        {"schema": "learning"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True)
    source_error_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("learning.errors.id"), nullable=True, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    mechanism: Mapped[str] = mapped_column(Text, nullable=False)
    predicted_effect_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    scope_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    uncertainty: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    value_of_information: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="proposed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Experiment(Base):
    __tablename__ = "experiments"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("status IN ('planned','running','completed','validated','rejected')", name="ck_learning_experiment_status"),
        CheckConstraint("significance >= 0 AND significance <= 1", name="ck_learning_experiment_significance"),
        {"schema": "learning"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True)
    hypothesis_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("learning.hypotheses.id"), nullable=False, index=True)
    control_group_def_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    treatment_group_def_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    objective_weights_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="offline")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="planned")
    result_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    significance: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LearnedRule(Base):
    __tablename__ = "learned_rules"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("status IN ('experimental','validated','active','deprecated')", name="ck_learning_rule_status"),
        {"schema": "learning"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True)
    hypothesis_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("learning.hypotheses.id"), nullable=False, index=True)
    experiment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("learning.experiments.id"), nullable=False, index=True)
    capability: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    rule_definition_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    scope_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="experimental")
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class RuleTransition(Base):
    __tablename__ = "rule_transitions"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "learning"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rule_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("learning.learned_rules.id"), nullable=False, index=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False)
    from_status: Mapped[str] = mapped_column(String(40), nullable=False)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FeedbackSignal(Base):
    __tablename__ = "feedback_signals"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("value >= -1 AND value <= 1", name="ck_learning_feedback_value"),
        UniqueConstraint("owner_id", "source_ref", "signal_type", name="uq_learning_feedback_source"),
        {"schema": "learning"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True)
    decision_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    signal_type: Mapped[str] = mapped_column(String(40), nullable=False)
    domain: Mapped[str] = mapped_column(String(120), nullable=False, default="general")
    value: Mapped[float] = mapped_column(Float, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class MetricObservation(Base):
    __tablename__ = "metric_observations"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("sample_size > 0", name="ck_learning_metric_sample_size"),
        {"schema": "learning"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True)
    capability: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    rule_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("learning.learned_rules.id"), nullable=True)
    phase: Mapped[str] = mapped_column(String(20), nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    sample_size: Mapped[int] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
