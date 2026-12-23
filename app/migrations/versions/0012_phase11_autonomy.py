"""phase 11 controlled autonomy

Revision ID: 0012_phase11
Revises: 0011_phase10
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0012_phase11"
down_revision = "0011_phase10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS autonomy")

    op.create_table(
        "autonomy_matrix",
        sa.Column("domain", sa.String(128), primary_key=True),
        sa.Column("current_level", sa.String(8), nullable=False),
        sa.Column("last_changed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("changed_reason", sa.Text(), nullable=False),
        schema="autonomy",
    )
    op.create_table(
        "autonomy_score_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("domain", sa.String(128), nullable=False),
        sa.Column("period", sa.String(64), nullable=False),
        sa.Column("success_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failure_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("override_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("critical_failure_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("computed_score", sa.Float(), nullable=False),
        schema="autonomy",
    )
    op.create_index("ix_autonomy_score_domain", "autonomy_score_history", ["domain"], schema="autonomy")

    op.create_table(
        "autonomy_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("domain", sa.String(128), nullable=False),
        sa.Column("action_ref", sa.String(128), nullable=False),
        sa.Column("level_at_decision", sa.String(8), nullable=False),
        sa.Column("effect", sa.String(32), nullable=False),
        sa.Column("confirmation_required", sa.Boolean(), nullable=False),
        sa.Column("confirmation_strength", sa.String(32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("blast_radius_score", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        schema="autonomy",
    )
    op.create_index("ix_autonomy_decision_domain", "autonomy_decisions", ["domain"], schema="autonomy")
    op.create_index("ix_autonomy_decision_action", "autonomy_decisions", ["action_ref"], schema="autonomy")

    op.create_table(
        "autonomy_incidents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("domain", sa.String(128), nullable=False),
        sa.Column("action_ref", sa.String(128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(32), nullable=False),
        sa.Column("caused_decay", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        schema="autonomy",
    )
    op.create_index("ix_autonomy_incident_domain", "autonomy_incidents", ["domain"], schema="autonomy")

    op.create_table(
        "child_autonomy_profiles",
        sa.Column("child_member_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("domain", sa.String(128), primary_key=True),
        sa.Column("max_level", sa.String(8), nullable=False),
        sa.Column("requires_parent_confirmation", sa.Boolean(), nullable=False, server_default=sa.true()),
        schema="autonomy",
    )

    defaults = [
        ("search", "A3"),
        ("task_organization", "A3"),
        ("calendar", "A3"),
        ("reminders", "A4"),
        ("purchases", "A2"),
        ("communications", "A1"),
        ("financial_analysis", "A2"),
        ("financial_transaction", "A0"),
        ("governance", "A-1"),
        ("immutable_core", "A-1"),
    ]
    for domain, level in defaults:
        op.execute(
            sa.text(
                "INSERT INTO autonomy.autonomy_matrix "
                "(domain,current_level,changed_reason) "
                "VALUES (:domain,:level,'canonical_default')"
            ).bindparams(domain=domain, level=level)
        )


def downgrade() -> None:
    op.drop_table("child_autonomy_profiles", schema="autonomy")
    op.drop_index("ix_autonomy_incident_domain", table_name="autonomy_incidents", schema="autonomy")
    op.drop_table("autonomy_incidents", schema="autonomy")
    op.drop_index("ix_autonomy_decision_action", table_name="autonomy_decisions", schema="autonomy")
    op.drop_index("ix_autonomy_decision_domain", table_name="autonomy_decisions", schema="autonomy")
    op.drop_table("autonomy_decisions", schema="autonomy")
    op.drop_index("ix_autonomy_score_domain", table_name="autonomy_score_history", schema="autonomy")
    op.drop_table("autonomy_score_history", schema="autonomy")
    op.drop_table("autonomy_matrix", schema="autonomy")
    op.execute("DROP SCHEMA IF EXISTS autonomy")
