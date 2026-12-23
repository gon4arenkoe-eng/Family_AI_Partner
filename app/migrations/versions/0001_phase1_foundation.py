"""Phase 1 foundation.

Revision ID: 0001_phase1
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_phase1"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE SCHEMA IF NOT EXISTS platform")
    op.execute("CREATE SCHEMA IF NOT EXISTS audit")
    op.execute("CREATE SCHEMA IF NOT EXISTS core_immutable")

    op.create_table(
        "system_versions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
        ),
        sa.Column(
            "component",
            sa.String(120),
            nullable=False,
        ),
        sa.Column(
            "version",
            sa.String(80),
            nullable=False,
        ),
        sa.Column(
            "changelog",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "rollback_target",
            sa.String(80),
            nullable=True,
        ),
        sa.Column(
            "applied_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("component", "version"),
        schema="platform",
    )

    op.create_table(
        "events_outbox",
        sa.Column(
            "event_id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
        ),
        sa.Column(
            "event_type",
            sa.String(160),
            nullable=False,
        ),
        sa.Column(
            "schema_version",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
        sa.Column(
            "payload",
            postgresql.JSONB(),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(30),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "correlation_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "attempts",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "last_error",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "published_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="platform",
    )

    op.create_index(
        "ix_events_outbox_status",
        "events_outbox",
        ["status"],
        schema="platform",
    )

    op.create_index(
        "ix_events_outbox_correlation_id",
        "events_outbox",
        ["correlation_id"],
        schema="platform",
    )

    op.create_table(
        "idempotency_keys",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
        ),
        sa.Column(
            "actor_id",
            sa.String(160),
            nullable=False,
        ),
        sa.Column(
            "scope",
            sa.String(160),
            nullable=False,
        ),
        sa.Column(
            "key",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "request_hash",
            sa.String(128),
            nullable=False,
        ),
        sa.Column(
            "response",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.Column(
            "status_code",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "actor_id",
            "scope",
            "key",
            name="uq_idempotency_actor_scope_key",
        ),
        schema="platform",
    )

    op.create_table(
        "processed_events",
        sa.Column(
            "event_id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
        ),
        sa.Column(
            "consumer",
            sa.String(120),
            primary_key=True,
        ),
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="platform",
    )

    op.create_table(
        "platform_effects",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
        ),
        sa.Column(
            "effect_key",
            sa.String(255),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "payload",
            postgresql.JSONB(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="platform",
    )

    op.create_table(
        "audit_log",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
        ),
        sa.Column(
            "correlation_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "actor_id",
            sa.String(160),
            nullable=True,
        ),
        sa.Column(
            "action_type",
            sa.String(160),
            nullable=False,
        ),
        sa.Column(
            "payload_hash",
            sa.String(128),
            nullable=False,
        ),
        sa.Column(
            "record_hash",
            sa.String(128),
            nullable=False,
        ),
        sa.Column(
            "previous_hash",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="audit",
    )


def downgrade():
    op.drop_table("audit_log", schema="audit")
    op.drop_table("platform_effects", schema="platform")
    op.drop_table("processed_events", schema="platform")
    op.drop_table("idempotency_keys", schema="platform")
    op.drop_table("events_outbox", schema="platform")
    op.drop_table("system_versions", schema="platform")
