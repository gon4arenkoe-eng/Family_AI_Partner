import enum
import uuid
from datetime import datetime
from typing import ClassVar

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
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


class MemoryType(str, enum.Enum):
    SESSION = "session"
    WORKING = "working"
    EPISODIC = "episodic"
    SEMANTIC = "semantic"
    PROCEDURAL = "procedural"
    AUTOBIOGRAPHICAL = "autobiographical"
    FAMILY = "family"
    GOAL = "goal"
    PROJECT = "project"
    DECISION = "decision"
    EXPERIENCE = "experience"
    ERROR = "error"
    PREFERENCE = "preference"
    FACT = "fact"
    STRATEGY = "strategy"
    SYSTEM = "system"


class EpistemicStatus(str, enum.Enum):
    FACT = "fact"
    INFERENCE = "inference"
    HYPOTHESIS = "hypothesis"
    ASSUMPTION = "assumption"
    UNKNOWN = "unknown"


class ContradictionResolution(str, enum.Enum):
    PENDING = "pending"
    A_WINS = "a_wins"
    B_WINS = "b_wins"
    BOTH_VALID_DIFFERENT_SCOPE = "both_valid_different_scope"
    MERGED = "merged"


class MemoryObject(Base):
    __tablename__ = "memory_objects"
    __table_args__: ClassVar[tuple] = (
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_memory_confidence"),
        CheckConstraint("importance >= 0 AND importance <= 1", name="ck_memory_importance"),
        CheckConstraint(
            "provenance_json ?& ARRAY['source','timestamp','confidence','owner','scope']",
            name="ck_memory_provenance_required",
        ),
        {"schema": "memory"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("identity.members.id"),
        nullable=False,
        index=True,
    )
    memory_type: Mapped[MemoryType] = mapped_column(
        Enum(
            MemoryType,
            name="memory_type",
            schema="memory",
            values_callable=lambda cls: [e.value for e in cls],
        ),
        nullable=False,
        index=True,
    )
    content: Mapped[dict] = mapped_column(JSON, nullable=False)
    content_ciphertext: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(64), nullable=False)
    epistemic_status: Mapped[EpistemicStatus] = mapped_column(
        Enum(
            EpistemicStatus,
            name="epistemic_status",
            schema="memory",
            values_callable=lambda cls: [e.value for e in cls],
        ),
        nullable=False,
        default=EpistemicStatus.UNKNOWN,
    )
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    importance: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    source: Mapped[str] = mapped_column(String(255), nullable=False)
    provenance_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    privacy_domain: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    subject_key: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    superseded_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("memory.memory_objects.id"),
        nullable=True,
    )


class MemoryLineage(Base):
    __tablename__ = "memory_lineage"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "memory"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    memory_object_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("memory.memory_objects.id"),
        nullable=False,
        index=True,
    )
    derived_from_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), nullable=False)
    transformation_type: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class MemoryContradiction(Base):
    __tablename__ = "memory_contradictions"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "memory"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    object_a_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("memory.memory_objects.id"),
        nullable=False,
        index=True,
    )
    object_b_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("memory.memory_objects.id"),
        nullable=False,
        index=True,
    )
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    resolution: Mapped[ContradictionResolution] = mapped_column(
        Enum(
            ContradictionResolution,
            name="contradiction_resolution",
            schema="memory",
            values_callable=lambda cls: [e.value for e in cls],
        ),
        nullable=False,
        default=ContradictionResolution.PENDING,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MemoryConsolidationLog(Base):
    __tablename__ = "memory_consolidation_log"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "memory"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), nullable=False)
    result_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("memory.memory_objects.id"),
        nullable=False,
    )
    strategy: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class MemoryRetentionPolicy(Base):
    __tablename__ = "memory_retention_policy"
    __table_args__: ClassVar[tuple] = (
        UniqueConstraint("memory_type", name="uq_memory_retention_type"),
        {"schema": "memory"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    memory_type: Mapped[MemoryType] = mapped_column(
        Enum(
            MemoryType,
            name="memory_type",
            schema="memory",
            values_callable=lambda cls: [e.value for e in cls],
        ),
        nullable=False,
    )
    ttl_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    revalidation_interval_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
