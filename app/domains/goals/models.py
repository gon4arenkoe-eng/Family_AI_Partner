import enum
import uuid
from datetime import datetime
from typing import ClassVar

from sqlalchemy import (
    ARRAY,
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.base import Base


class HierarchyLevel(str, enum.Enum):
    L0_STABILITY = "l0_stability"
    L1_LONG_TERM_INTEREST = "l1_long_term_interest"
    L2_STRATEGIC_GOAL = "l2_strategic_goal"
    L3_PROJECT = "l3_project"
    L4_TASK = "l4_task"


class WorkStatus(str, enum.Enum):
    PROPOSED = "proposed"
    ACTIVE = "active"
    STALLED = "stalled"
    BLOCKED = "blocked"
    DONE = "done"
    CANCELLED = "cancelled"


class CommitmentStatus(str, enum.Enum):
    OPEN = "open"
    KEPT = "kept"
    BROKEN = "broken"
    CANCELLED = "cancelled"


class Goal(Base):
    __tablename__ = "goals"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("importance >= 0 AND importance <= 1", name="ck_goal_importance"),
        {"schema": "goals"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("identity.members.id"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    hierarchy_level: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default=WorkStatus.ACTIVE.value)
    importance: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    target_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    success_criteria: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    privacy_domain: Mapped[str] = mapped_column(String(160), nullable=False, default="goals")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Project(Base):
    __tablename__ = "projects"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("risk >= 0 AND risk <= 1", name="ck_project_risk"),
        {"schema": "goals"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("identity.members.id"),
        nullable=False,
        index=True,
    )
    goal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("goals.goals.id"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default=WorkStatus.ACTIVE.value)
    risk: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    resource_budget_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Task(Base):
    __tablename__ = "tasks"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("goal_alignment >= 0 AND goal_alignment <= 1", name="ck_task_alignment"),
        CheckConstraint("risk >= 0 AND risk <= 1", name="ck_task_risk"),
        CheckConstraint(
            "opportunity_cost >= 0 AND opportunity_cost <= 1",
            name="ck_task_opportunity_cost",
        ),
        CheckConstraint("effort_hours >= 0", name="ck_task_effort"),
        {"schema": "goals"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("identity.members.id"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("goals.projects.id"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default=WorkStatus.ACTIVE.value)
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    effort_hours: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    available_resource_hours: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    risk: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    goal_alignment: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    opportunity_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    dependency_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=False, default=list
    )
    stalled_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    minimum_viable_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Commitment(Base):
    __tablename__ = "commitments"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "goals"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("identity.members.id"),
        nullable=False,
        index=True,
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("goals.tasks.id"),
        nullable=False,
        index=True,
    )
    promise: Mapped[str] = mapped_column(Text, nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default=CommitmentStatus.OPEN.value
    )
    requires_confirmation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
