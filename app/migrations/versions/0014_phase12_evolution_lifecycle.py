"""persist the phase 12 candidate lifecycle and audit trail

Revision ID: 0014_phase12_lifecycle
Revises: 0013_phase12
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0014_phase12_lifecycle"
down_revision = "0013_phase12"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "evolution_proposals",
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=True),
        schema="evolution",
    )
    op.add_column(
        "evolution_proposals",
        sa.Column("human_approved_at", sa.DateTime(timezone=True), nullable=True),
        schema="evolution",
    )
    op.add_column(
        "evolution_proposals",
        sa.Column("human_approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        schema="evolution",
    )
    op.add_column(
        "evolution_proposals",
        sa.Column("priority_score", sa.Float(), nullable=False, server_default="0"),
        schema="evolution",
    )
    op.create_foreign_key(
        "fk_evolution_proposals_owner",
        "evolution_proposals",
        "members",
        ["owner_id"],
        ["id"],
        source_schema="evolution",
        referent_schema="identity",
    )
    op.create_foreign_key(
        "fk_evolution_proposals_human_approver",
        "evolution_proposals",
        "members",
        ["human_approved_by"],
        ["id"],
        source_schema="evolution",
        referent_schema="identity",
    )
    op.create_foreign_key(
        "fk_evolution_proposals_candidate",
        "evolution_proposals",
        "change_candidates",
        ["linked_candidate_id"],
        ["id"],
        source_schema="evolution",
        referent_schema="validation",
    )
    op.create_unique_constraint(
        "uq_evolution_proposal_candidate",
        "evolution_proposals",
        ["linked_candidate_id"],
        schema="evolution",
    )
    op.create_check_constraint(
        "ck_evolution_proposal_state",
        "evolution_proposals",
        "state IN ('proposed','candidate','tested','validated','shadow','canary','parallel','production','rejected','rolled_back')",
        schema="evolution",
    )
    op.create_check_constraint(
        "ck_evolution_budget_usage",
        "evolution_budget",
        "max_concurrent_candidates > 0 AND used >= 0 AND used <= max_concurrent_candidates",
        schema="evolution",
    )
    op.create_table(
        "evolution_audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("from_state", sa.String(32), nullable=True),
        sa.Column("to_state", sa.String(32), nullable=False),
        sa.Column("details_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["proposal_id"], ["evolution.evolution_proposals.id"], name="fk_evolution_audit_proposal"),
        sa.ForeignKeyConstraint(["candidate_id"], ["validation.change_candidates.id"], name="fk_evolution_audit_candidate"),
        sa.ForeignKeyConstraint(["actor_id"], ["identity.members.id"], name="fk_evolution_audit_actor"),
        schema="evolution",
    )
    op.create_index(
        "ix_evolution_audit_events_proposal_id",
        "evolution_audit_events",
        ["proposal_id"],
        schema="evolution",
    )
    op.create_index(
        "ix_evolution_proposals_owner_id",
        "evolution_proposals",
        ["owner_id"],
        schema="evolution",
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION evolution.reject_audit_mutation()
        RETURNS trigger AS $$
        BEGIN
          RAISE EXCEPTION 'evolution audit events are append-only';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_evolution_audit_append_only
        BEFORE UPDATE OR DELETE ON evolution.evolution_audit_events
        FOR EACH ROW EXECUTE FUNCTION evolution.reject_audit_mutation()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_evolution_audit_append_only ON evolution.evolution_audit_events")
    op.execute("DROP FUNCTION IF EXISTS evolution.reject_audit_mutation()")
    op.drop_index("ix_evolution_proposals_owner_id", table_name="evolution_proposals", schema="evolution")
    op.drop_index("ix_evolution_audit_events_proposal_id", table_name="evolution_audit_events", schema="evolution")
    op.drop_table("evolution_audit_events", schema="evolution")
    op.drop_constraint("ck_evolution_budget_usage", "evolution_budget", schema="evolution", type_="check")
    op.drop_constraint("ck_evolution_proposal_state", "evolution_proposals", schema="evolution", type_="check")
    op.drop_constraint("uq_evolution_proposal_candidate", "evolution_proposals", schema="evolution", type_="unique")
    op.drop_constraint("fk_evolution_proposals_candidate", "evolution_proposals", schema="evolution", type_="foreignkey")
    op.drop_constraint("fk_evolution_proposals_human_approver", "evolution_proposals", schema="evolution", type_="foreignkey")
    op.drop_constraint("fk_evolution_proposals_owner", "evolution_proposals", schema="evolution", type_="foreignkey")
    op.drop_column("evolution_proposals", "human_approved_by", schema="evolution")
    op.drop_column("evolution_proposals", "human_approved_at", schema="evolution")
    op.drop_column("evolution_proposals", "priority_score", schema="evolution")
    op.drop_column("evolution_proposals", "owner_id", schema="evolution")
