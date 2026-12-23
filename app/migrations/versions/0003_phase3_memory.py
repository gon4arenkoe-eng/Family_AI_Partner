"""Phase 3 memory.

Revision ID: 0003_phase3
Revises: 0002_phase2
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision = "0003_phase3"
down_revision = "0002_phase2"
branch_labels = None
depends_on = None

MEMORY_TYPES = (
    "session",
    "working",
    "episodic",
    "semantic",
    "procedural",
    "autobiographical",
    "family",
    "goal",
    "project",
    "decision",
    "experience",
    "error",
    "preference",
    "fact",
    "strategy",
    "system",
)

EPISTEMIC = ("fact", "inference", "hypothesis", "assumption", "unknown")
RESOLUTIONS = (
    "pending",
    "a_wins",
    "b_wins",
    "both_valid_different_scope",
    "merged",
)


def upgrade():
    op.execute("CREATE SCHEMA IF NOT EXISTS memory")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    memory_type = postgresql.ENUM(*MEMORY_TYPES, name="memory_type", schema="memory", create_type=False)
    epistemic = postgresql.ENUM(*EPISTEMIC, name="epistemic_status", schema="memory", create_type=False)
    resolution = postgresql.ENUM(
        *RESOLUTIONS,
        name="contradiction_resolution",
        schema="memory",
        create_type=False,
    )
    memory_type.create(op.get_bind(), checkfirst=True)
    epistemic.create(op.get_bind(), checkfirst=True)
    resolution.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "memory_objects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("memory_type", memory_type, nullable=False),
        sa.Column("content", postgresql.JSONB(), nullable=False),
        sa.Column("content_ciphertext", sa.Text(), nullable=True),
        sa.Column("is_sensitive", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("embedding", Vector(64), nullable=False),
        sa.Column("epistemic_status", epistemic, nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("importance", sa.Float(), nullable=False),
        sa.Column("source", sa.String(length=255), nullable=False),
        sa.Column("provenance_json", postgresql.JSONB(), nullable=False),
        sa.Column("privacy_domain", sa.String(length=160), nullable=False),
        sa.Column("subject_key", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "superseded_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("memory.memory_objects.id"),
            nullable=True,
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_memory_confidence",
        ),
        sa.CheckConstraint(
            "importance >= 0 AND importance <= 1",
            name="ck_memory_importance",
        ),
        sa.CheckConstraint(
            "provenance_json ?& ARRAY['source','timestamp','confidence','owner','scope']",
            name="ck_memory_provenance_required",
        ),
        schema="memory",
    )
    op.create_index(
        "ix_memory_objects_owner",
        "memory_objects",
        ["owner_id"],
        schema="memory",
    )
    op.create_index(
        "ix_memory_objects_subject",
        "memory_objects",
        ["subject_key"],
        schema="memory",
    )
    op.create_index(
        "ix_memory_objects_privacy_domain",
        "memory_objects",
        ["privacy_domain"],
        schema="memory",
    )
    op.execute(
        "CREATE INDEX ix_memory_embedding_hnsw "
        "ON memory.memory_objects USING hnsw (embedding vector_cosine_ops)"
    )

    op.create_table(
        "memory_lineage",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "memory_object_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("memory.memory_objects.id"),
            nullable=False,
        ),
        sa.Column(
            "derived_from_ids",
            postgresql.ARRAY(postgresql.UUID(as_uuid=True)),
            nullable=False,
        ),
        sa.Column("transformation_type", sa.String(length=160), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="memory",
    )

    op.create_table(
        "memory_contradictions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "object_a_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("memory.memory_objects.id"),
            nullable=False,
        ),
        sa.Column(
            "object_b_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("memory.memory_objects.id"),
            nullable=False,
        ),
        sa.Column(
            "detected_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "resolution",
            resolution,
            nullable=False,
            server_default="pending",
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        schema="memory",
    )

    op.create_table(
        "memory_consolidation_log",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "source_ids",
            postgresql.ARRAY(postgresql.UUID(as_uuid=True)),
            nullable=False,
        ),
        sa.Column(
            "result_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("memory.memory_objects.id"),
            nullable=False,
        ),
        sa.Column("strategy", sa.String(length=160), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="memory",
    )

    op.create_table(
        "memory_retention_policy",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("memory_type", memory_type, nullable=False, unique=True),
        sa.Column("ttl_seconds", sa.Integer(), nullable=True),
        sa.Column("revalidation_interval_seconds", sa.Integer(), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=False),
        schema="memory",
    )

    policies = {
        "session": (86400, 3600, "Session memory is short-lived."),
        "working": (604800, 86400, "Working memory expires after active use."),
        "episodic": (15552000, 2592000, "Episodes are retained for six months by default."),
        "semantic": (None, 7776000, "Semantic knowledge persists but is periodically revalidated."),
        "procedural": (None, 15552000, "Procedures persist and are periodically revalidated."),
        "autobiographical": (None, 15552000, "Autobiographical memory is long-lived."),
        "family": (None, 7776000, "Family memory is critical and has no automatic TTL."),
        "goal": (None, 2592000, "Goals persist until explicitly superseded."),
        "project": (31536000, 2592000, "Closed project context can age out after one year."),
        "decision": (None, 15552000, "Decision records are retained for accountability."),
        "experience": (31536000, 7776000, "Experience memory ages out after one year."),
        "error": (None, 7776000, "Error memory is retained to prevent recurrence."),
        "preference": (None, 2592000, "Preferences persist but require periodic revalidation."),
        "fact": (None, 2592000, "Facts persist but require periodic revalidation."),
        "strategy": (None, 7776000, "Strategies persist while being periodically revalidated."),
        "system": (None, 15552000, "System memory is retained for platform continuity."),
    }
    table = sa.table(
        "memory_retention_policy",
        sa.column("memory_type", memory_type),
        sa.column("ttl_seconds", sa.Integer()),
        sa.column("revalidation_interval_seconds", sa.Integer()),
        sa.column("rationale", sa.Text()),
        schema="memory",
    )
    op.bulk_insert(
        table,
        [
            {
                "memory_type": name,
                "ttl_seconds": values[0],
                "revalidation_interval_seconds": values[1],
                "rationale": values[2],
            }
            for name, values in policies.items()
        ],
    )


def downgrade():
    op.drop_table("memory_retention_policy", schema="memory")
    op.drop_table("memory_consolidation_log", schema="memory")
    op.drop_table("memory_contradictions", schema="memory")
    op.drop_table("memory_lineage", schema="memory")
    op.drop_index("ix_memory_embedding_hnsw", table_name="memory_objects", schema="memory")
    op.drop_table("memory_objects", schema="memory")
    postgresql.ENUM(
        *RESOLUTIONS,
        name="contradiction_resolution",
        schema="memory",
    ).drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(
        *EPISTEMIC,
        name="epistemic_status",
        schema="memory",
    ).drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(
        *MEMORY_TYPES,
        name="memory_type",
        schema="memory",
    ).drop(op.get_bind(), checkfirst=True)
    op.execute("DROP SCHEMA IF EXISTS memory")
