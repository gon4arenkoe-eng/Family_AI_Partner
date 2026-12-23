from __future__ import annotations

import uuid
from datetime import datetime
from typing import ClassVar

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.base import Base


class AutonomyMatrixRecord(Base):
    __tablename__ = "autonomy_matrix"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "autonomy"}

    domain: Mapped[str] = mapped_column(String(128), primary_key=True)
    current_level: Mapped[str] = mapped_column(String(8), nullable=False)
    last_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    changed_reason: Mapped[str] = mapped_column(Text, nullable=False)


class AutonomyScoreHistoryRecord(Base):
    __tablename__ = "autonomy_score_history"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "autonomy"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    domain: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    period: Mapped[str] = mapped_column(String(64), nullable=False)
    success_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    override_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    critical_failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    computed_score: Mapped[float] = mapped_column(Float, nullable=False)


class AutonomyDecisionRecord(Base):
    __tablename__ = "autonomy_decisions"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "autonomy"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    domain: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    action_ref: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    level_at_decision: Mapped[str] = mapped_column(String(8), nullable=False)
    effect: Mapped[str] = mapped_column(String(32), nullable=False)
    confirmation_required: Mapped[bool] = mapped_column(Boolean, nullable=False)
    confirmation_strength: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    blast_radius_score: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AutonomyIncidentRecord(Base):
    __tablename__ = "autonomy_incidents"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "autonomy"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    domain: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    action_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    caused_decay: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ChildAutonomyProfileRecord(Base):
    __tablename__ = "child_autonomy_profiles"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "autonomy"}

    child_member_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    domain: Mapped[str] = mapped_column(String(128), primary_key=True)
    max_level: Mapped[str] = mapped_column(String(8), nullable=False)
    requires_parent_confirmation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
