"""Phase 5 decision intelligence.

Revision ID: 0005_phase5
Revises: 0004_phase4
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005_phase5"
down_revision = "0004_phase4"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA IF NOT EXISTS decision")

    op.create_table(
        "decision_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("context_ref", sa.String(255), nullable=False),
        sa.Column("context_json", postgresql.JSONB(), nullable=False),
        sa.Column("facts_json", postgresql.JSONB(), nullable=False),
        sa.Column("options_json", postgresql.JSONB(), nullable=False),
        sa.Column("chosen_option", sa.String(255), nullable=False),
        sa.Column("reasoning_summary", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("significance", sa.Float(), nullable=False),
        sa.Column("key_uncertainty", sa.Text(), nullable=False),
        sa.Column("fallback_option", sa.String(255), nullable=False),
        sa.Column("actor", sa.String(20), nullable=False),
        sa.Column("action_selection", sa.String(40), nullable=False),
        sa.Column("wait_reason", sa.Text(), nullable=True),
        sa.Column("objective_weights_json", postgresql.JSONB(), nullable=False),
        sa.Column("evaluation_json", postgresql.JSONB(), nullable=False),
        sa.Column("temporal_context_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_decision_confidence",
        ),
        sa.CheckConstraint(
            "significance >= 0 AND significance <= 1",
            name="ck_decision_significance",
        ),
        schema="decision",
    )
    op.create_index(
        "ix_decision_records_owner",
        "decision_records",
        ["owner_id"],
        schema="decision",
    )

    op.create_table(
        "unknowns",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "decision_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("decision.decision_records.id"),
            nullable=False,
        ),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("importance", sa.Float(), nullable=False),
        sa.Column("resolution_status", sa.String(40), nullable=False),
        sa.Column("value_of_information", sa.Float(), nullable=False),
        sa.CheckConstraint(
            "importance >= 0 AND importance <= 1",
            name="ck_unknown_importance",
        ),
        schema="decision",
    )
    op.create_index(
        "ix_unknowns_decision",
        "unknowns",
        ["decision_id"],
        schema="decision",
    )

    op.create_table(
        "decision_overrides",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "decision_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("decision.decision_records.id"),
            nullable=False,
        ),
        sa.Column(
            "member_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("original_recommendation", sa.String(255), nullable=False),
        sa.Column("user_choice", sa.String(255), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("actual_outcome_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="decision",
    )
    op.create_index(
        "ix_decision_overrides_decision",
        "decision_overrides",
        ["decision_id"],
        schema="decision",
    )
    op.create_index(
        "ix_decision_overrides_member",
        "decision_overrides",
        ["member_id"],
        schema="decision",
    )

    op.create_table(
        "user_expertise_model",
        sa.Column(
            "member_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            primary_key=True,
        ),
        sa.Column("domain", sa.String(120), primary_key=True),
        sa.Column("expertise_level", sa.Float(), nullable=False),
        sa.Column("updated_from_overrides_count", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "expertise_level >= 0 AND expertise_level <= 1",
            name="ck_expertise_level",
        ),
        schema="decision",
    )

    op.create_table(
        "attention_queue",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("event_ref", sa.String(255), nullable=False),
        sa.Column("priority", sa.String(20), nullable=False),
        sa.Column("interruption_mode", sa.String(30), nullable=False),
        sa.Column("attention_cost", sa.Float(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="decision",
    )
    op.create_index(
        "ix_attention_queue_owner",
        "attention_queue",
        ["owner_id"],
        schema="decision",
    )

    op.create_table(
        "session_state",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "member_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("state_json", postgresql.JSONB(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        schema="decision",
    )
    op.create_index(
        "ix_session_state_member",
        "session_state",
        ["member_id"],
        schema="decision",
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION decision.prevent_decision_record_mutation()
        RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'decision_records are immutable';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER decision_records_immutable
        BEFORE UPDATE OR DELETE ON decision.decision_records
        FOR EACH ROW EXECUTE FUNCTION decision.prevent_decision_record_mutation();
        """
    )


def downgrade():
    op.execute(
        "DROP TRIGGER IF EXISTS decision_records_immutable ON decision.decision_records"
    )
    op.execute("DROP FUNCTION IF EXISTS decision.prevent_decision_record_mutation()")
    op.drop_table("session_state", schema="decision")
    op.drop_table("attention_queue", schema="decision")
    op.drop_table("user_expertise_model", schema="decision")
    op.drop_table("decision_overrides", schema="decision")
    op.drop_table("unknowns", schema="decision")
    op.drop_table("decision_records", schema="decision")
    op.execute("DROP SCHEMA IF EXISTS decision")
