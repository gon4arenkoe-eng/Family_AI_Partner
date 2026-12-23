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
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.base import Base


class FamilyStateProjection(Base):
    __tablename__ = "family_state"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "family_state"}

    family_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.families.id"), primary_key=True
    )
    current_context_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Relationship(Base):
    __tablename__ = "relationships"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("member_a_id <> member_b_id", name="ck_relationship_distinct_members"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_relationship_confidence"),
        UniqueConstraint(
            "family_id",
            "member_a_id",
            "member_b_id",
            "relationship_type",
            name="uq_relationship_family_pair_type",
        ),
        {"schema": "family_state"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    family_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.families.id"), nullable=False, index=True
    )
    member_a_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True
    )
    member_b_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="active")
    source_type: Mapped[str] = mapped_column(String(40), nullable=False, default="explicit")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    evidence_refs_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    dynamics_notes_ref: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("memory.memory_objects.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class FamilyRitual(Base):
    __tablename__ = "family_rituals"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "family_state"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    family_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.families.id"), nullable=False, index=True
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    frequency: Mapped[str] = mapped_column(String(120), nullable=False)
    last_occurred: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_expected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ResponsibilityAssignment(Base):
    __tablename__ = "responsibility_assignments"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "family_state"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    family_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.families.id"), nullable=False, index=True
    )
    member_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False
    )
    responsibility: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="active")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    privacy_domain: Mapped[str] = mapped_column(String(160), nullable=False, default="general")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FamilyLoadSignal(Base):
    __tablename__ = "family_load_signals"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("value >= 0 AND value <= 1", name="ck_family_load_value"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_family_load_confidence"),
        {"schema": "family_state"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    family_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.families.id"), nullable=False, index=True
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=False, index=True
    )
    signal_type: Mapped[str] = mapped_column(String(120), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    privacy_domain: Mapped[str] = mapped_column(String(160), nullable=False, default="general")
    source_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
