import uuid
from datetime import datetime
from typing import ClassVar

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.base import Base


class ChangeCandidate(Base):
    __tablename__ = "change_candidates"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint(
            "status IN ('candidate','validating','rejected','approved','shadow','canary','parallel','production','rolled_back')",
            name="ck_validation_candidate_status",
        ),
        CheckConstraint("risk_score >= 0 AND risk_score <= 1", name="ck_validation_candidate_risk"),
        {"schema": "validation"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True)
    creator_component: Mapped[str] = mapped_column(String(160), nullable=False)
    change_type: Mapped[str] = mapped_column(String(80), nullable=False)
    target: Mapped[str] = mapped_column(String(255), nullable=False)
    baseline_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    candidate_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    reversible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    touches_immutable_core: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="candidate")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ValidationRun(Base):
    __tablename__ = "validation_runs"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("status IN ('passed','failed','inconclusive')", name="ck_validation_run_status"),
        CheckConstraint("aggregate_score >= 0 AND aggregate_score <= 1", name="ck_validation_run_score"),
        {"schema": "validation"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("validation.change_candidates.id"), nullable=False, index=True)
    validator_component: Mapped[str] = mapped_column(String(160), nullable=False)
    validator_kind: Mapped[str] = mapped_column(String(80), nullable=False, default="deterministic")
    baseline_metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    candidate_metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    dimensions_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    reasons_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    aggregate_score: Mapped[float] = mapped_column(Float, nullable=False)
    regression_detected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CanaryDeployment(Base):
    __tablename__ = "canary_deployments"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("mode IN ('shadow','canary','parallel','production')", name="ck_validation_deployment_mode"),
        CheckConstraint("status IN ('running','completed','failed','rolled_back')", name="ck_validation_deployment_status"),
        CheckConstraint("traffic_fraction >= 0 AND traffic_fraction <= 1", name="ck_validation_traffic_fraction"),
        {"schema": "validation"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("validation.change_candidates.id"), nullable=False, index=True)
    mode: Mapped[str] = mapped_column(String(40), nullable=False)
    traffic_fraction: Mapped[float] = mapped_column(Float, nullable=False)
    incident_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="completed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class RollbackLog(Base):
    __tablename__ = "rollback_log"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "validation"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("validation.change_candidates.id"), nullable=False, index=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False)
    from_status: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    restored_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
