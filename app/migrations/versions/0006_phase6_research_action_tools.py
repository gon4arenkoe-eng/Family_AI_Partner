"""Phase 6 research, action and tools.

Revision ID: 0006_phase6
Revises: 0005_phase5
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006_phase6"
down_revision = "0005_phase5"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA IF NOT EXISTS action")

    op.create_table(
        "tools",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("capability", sa.String(160), nullable=False),
        sa.Column("category", sa.String(80), nullable=False),
        sa.Column("input_schema_json", postgresql.JSONB(), nullable=False),
        sa.Column("output_schema_json", postgresql.JSONB(), nullable=False),
        sa.Column("required_permission", sa.String(160), nullable=False),
        sa.Column("risk_category", sa.String(80), nullable=False),
        sa.Column("cost_estimate", sa.Float(), nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False),
        sa.Column("reversible", sa.Boolean(), nullable=False),
        sa.Column("health", sa.String(40), nullable=False),
        sa.Column("version", sa.String(40), nullable=False),
        sa.UniqueConstraint("name", "version", name="uq_action_tool_name_version"),
        schema="action",
    )
    op.create_index("ix_action_tools_capability", "tools", ["capability"], schema="action")

    op.create_table(
        "action_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("decision_ref", sa.String(255), nullable=True),
        sa.Column("steps_json", postgresql.JSONB(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="action",
    )
    op.create_index("ix_action_plans_owner", "action_plans", ["owner_id"], schema="action")

    op.create_table(
        "action_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("action.action_plans.id"),
            nullable=False,
        ),
        sa.Column(
            "tool_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("action.tools.id"),
            nullable=False,
        ),
        sa.Column("domain", sa.String(120), nullable=False),
        sa.Column("capability", sa.String(160), nullable=False),
        sa.Column("category", sa.String(80), nullable=False),
        sa.Column("payload_json", postgresql.JSONB(), nullable=False),
        sa.Column("preconditions_json", postgresql.JSONB(), nullable=False),
        sa.Column("postconditions_json", postgresql.JSONB(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("risk_assessment_ref", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("governance_decision_ref", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("idempotency_key", sa.String(255), nullable=False),
        sa.Column("confirmation_required", sa.Boolean(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result_json", postgresql.JSONB(), nullable=False),
        sa.UniqueConstraint(
            "owner_id",
            "idempotency_key",
            name="uq_action_owner_idempotency",
        ),
        schema="action",
    )
    op.create_index("ix_action_records_owner", "action_records", ["owner_id"], schema="action")

    op.create_table(
        "action_effects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "action_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("action.action_records.id"),
            nullable=False,
        ),
        sa.Column("effect_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("action_id", name="uq_action_effect_once"),
        schema="action",
    )

    op.create_table(
        "action_quarantine",
        sa.Column(
            "action_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("action.action_records.id"),
            primary_key=True,
        ),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "quarantined_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        schema="action",
    )

    op.create_table(
        "autonomous_action_budget",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "member_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("domain", sa.String(120), nullable=False),
        sa.Column("period", sa.String(80), nullable=False),
        sa.Column("used", sa.Integer(), nullable=False),
        sa.Column("limit", sa.Integer(), nullable=False),
        sa.UniqueConstraint(
            "member_id",
            "domain",
            "period",
            name="uq_action_budget_member_domain_period",
        ),
        schema="action",
    )
    op.create_index(
        "ix_action_budget_member",
        "autonomous_action_budget",
        ["member_id"],
        schema="action",
    )

    op.create_table(
        "devices",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("device_type", sa.String(80), nullable=False),
        sa.Column("capabilities_json", postgresql.JSONB(), nullable=False),
        sa.Column("trust_level", sa.String(40), nullable=False),
        sa.Column("health_status", sa.String(40), nullable=False),
        sa.Column(
            "registered_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="action",
    )


def downgrade():
    op.drop_table("devices", schema="action")
    op.drop_table("autonomous_action_budget", schema="action")
    op.drop_table("action_quarantine", schema="action")
    op.drop_table("action_effects", schema="action")
    op.drop_table("action_records", schema="action")
    op.drop_table("action_plans", schema="action")
    op.drop_table("tools", schema="action")
    op.execute("DROP SCHEMA IF EXISTS action")
