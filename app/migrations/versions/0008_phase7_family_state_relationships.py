"""phase 7 family state and relationships

Revision ID: 0008_phase7
Revises: 0007_phase6_7
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008_phase7"
down_revision = "0007_phase6_7"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA IF NOT EXISTS family_state")

    op.create_table(
        "family_state",
        sa.Column(
            "family_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.families.id"),
            primary_key=True,
        ),
        sa.Column("current_context_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        schema="family_state",
    )

    op.create_table(
        "relationships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "family_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.families.id"),
            nullable=False,
        ),
        sa.Column(
            "member_a_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column(
            "member_b_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("relationship_type", sa.String(80), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("evidence_refs_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "dynamics_notes_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("memory.memory_objects.id"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("member_a_id <> member_b_id", name="ck_relationship_distinct_members"),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1", name="ck_relationship_confidence"
        ),
        sa.UniqueConstraint(
            "family_id",
            "member_a_id",
            "member_b_id",
            "relationship_type",
            name="uq_relationship_family_pair_type",
        ),
        schema="family_state",
    )
    op.create_index(
        "ix_family_state_relationship_family", "relationships", ["family_id"], schema="family_state"
    )
    op.create_index(
        "ix_family_state_relationship_a", "relationships", ["member_a_id"], schema="family_state"
    )
    op.create_index(
        "ix_family_state_relationship_b", "relationships", ["member_b_id"], schema="family_state"
    )

    op.create_table(
        "family_rituals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "family_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.families.id"),
            nullable=False,
        ),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("frequency", sa.String(120), nullable=False),
        sa.Column("last_occurred", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_expected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        schema="family_state",
    )
    op.create_index(
        "ix_family_state_ritual_family", "family_rituals", ["family_id"], schema="family_state"
    )

    op.create_table(
        "responsibility_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "family_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.families.id"),
            nullable=False,
        ),
        sa.Column(
            "member_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("responsibility", sa.Text(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("privacy_domain", sa.String(160), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        schema="family_state",
    )
    op.create_index(
        "ix_family_state_responsibility_family",
        "responsibility_assignments",
        ["family_id"],
        schema="family_state",
    )
    op.create_index(
        "ix_family_state_responsibility_member",
        "responsibility_assignments",
        ["member_id"],
        schema="family_state",
    )

    op.create_table(
        "family_load_signals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "family_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.families.id"),
            nullable=False,
        ),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("signal_type", sa.String(120), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("privacy_domain", sa.String(160), nullable=False),
        sa.Column("source_ref", sa.String(255), nullable=True),
        sa.Column(
            "detected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("value >= 0 AND value <= 1", name="ck_family_load_value"),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1", name="ck_family_load_confidence"
        ),
        schema="family_state",
    )
    op.create_index(
        "ix_family_state_load_family", "family_load_signals", ["family_id"], schema="family_state"
    )
    op.create_index(
        "ix_family_state_load_owner", "family_load_signals", ["owner_id"], schema="family_state"
    )
    op.create_index(
        "ix_family_state_load_detected", "family_load_signals", ["detected_at"], schema="family_state"
    )


def downgrade():
    op.drop_table("family_load_signals", schema="family_state")
    op.drop_table("responsibility_assignments", schema="family_state")
    op.drop_table("family_rituals", schema="family_state")
    op.drop_table("relationships", schema="family_state")
    op.drop_table("family_state", schema="family_state")
    op.execute("DROP SCHEMA IF EXISTS family_state")
