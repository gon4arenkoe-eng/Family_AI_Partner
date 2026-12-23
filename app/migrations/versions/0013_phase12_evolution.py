"""phase 12 evolution engine

Revision ID: 0013_phase12
Revises: 0012_phase11
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0013_phase12"
down_revision = "0012_phase11"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS evolution")
    op.create_table(
        "evolution_proposals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("proposed_change_type", sa.String(64), nullable=False),
        sa.Column("target", sa.String(200), nullable=False),
        sa.Column("generated_by", sa.String(128), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("payload_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("requires_human_approval", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("visible_in_audit", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("linked_candidate_id", postgresql.UUID(as_uuid=True)),
        sa.Column("state", sa.String(32), nullable=False, server_default="proposed"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        schema="evolution",
    )
    op.create_index("ix_evolution_proposals_target", "evolution_proposals", ["target"], schema="evolution")
    op.create_table(
        "evolution_budget",
        sa.Column("period", sa.String(64), primary_key=True),
        sa.Column("max_concurrent_candidates", sa.Integer(), nullable=False),
        sa.Column("used", sa.Integer(), nullable=False, server_default="0"),
        schema="evolution",
    )
    op.execute(
        "INSERT INTO evolution.evolution_budget(period,max_concurrent_candidates,used) "
        "VALUES ('default',3,0)"
    )


def downgrade() -> None:
    op.drop_table("evolution_budget", schema="evolution")
    op.drop_index("ix_evolution_proposals_target", table_name="evolution_proposals", schema="evolution")
    op.drop_table("evolution_proposals", schema="evolution")
    op.execute("DROP SCHEMA IF EXISTS evolution")
