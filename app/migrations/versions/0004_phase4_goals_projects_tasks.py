"""Phase 4 goals, projects and tasks.

Revision ID: 0004_phase4
Revises: 0003_phase3
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004_phase4"
down_revision = "0003_phase3"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA IF NOT EXISTS goals")

    op.create_table(
        "goals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("hierarchy_level", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("importance", sa.Float(), nullable=False),
        sa.Column("target_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("success_criteria", postgresql.JSONB(), nullable=False),
        sa.Column("privacy_domain", sa.String(length=160), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "importance >= 0 AND importance <= 1",
            name="ck_goal_importance",
        ),
        schema="goals",
    )
    op.create_index("ix_goals_owner", "goals", ["owner_id"], schema="goals")

    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column(
            "goal_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("goals.goals.id"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("risk", sa.Float(), nullable=False),
        sa.Column("resource_budget_hours", sa.Float(), nullable=False),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("risk >= 0 AND risk <= 1", name="ck_project_risk"),
        schema="goals",
    )
    op.create_index("ix_projects_owner", "projects", ["owner_id"], schema="goals")
    op.create_index("ix_projects_goal", "projects", ["goal_id"], schema="goals")

    op.create_table(
        "tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("goals.projects.id"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("effort_hours", sa.Float(), nullable=False),
        sa.Column("available_resource_hours", sa.Float(), nullable=False),
        sa.Column("risk", sa.Float(), nullable=False),
        sa.Column("goal_alignment", sa.Float(), nullable=False),
        sa.Column("opportunity_cost", sa.Float(), nullable=False),
        sa.Column(
            "dependency_ids",
            postgresql.ARRAY(postgresql.UUID(as_uuid=True)),
            nullable=False,
        ),
        sa.Column("stalled_reason", sa.Text(), nullable=True),
        sa.Column("minimum_viable_action", sa.Text(), nullable=True),
        sa.Column("result_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "goal_alignment >= 0 AND goal_alignment <= 1",
            name="ck_task_alignment",
        ),
        sa.CheckConstraint("risk >= 0 AND risk <= 1", name="ck_task_risk"),
        sa.CheckConstraint(
            "opportunity_cost >= 0 AND opportunity_cost <= 1",
            name="ck_task_opportunity_cost",
        ),
        sa.CheckConstraint("effort_hours >= 0", name="ck_task_effort"),
        schema="goals",
    )
    op.create_index("ix_tasks_owner", "tasks", ["owner_id"], schema="goals")
    op.create_index("ix_tasks_project", "tasks", ["project_id"], schema="goals")

    op.create_table(
        "commitments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("goals.tasks.id"),
            nullable=False,
        ),
        sa.Column("promise", sa.Text(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("requires_confirmation", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="goals",
    )
    op.create_index(
        "ix_commitments_owner",
        "commitments",
        ["owner_id"],
        schema="goals",
    )
    op.create_index(
        "ix_commitments_task",
        "commitments",
        ["task_id"],
        schema="goals",
    )


def downgrade():
    op.drop_table("commitments", schema="goals")
    op.drop_table("tasks", schema="goals")
    op.drop_table("projects", schema="goals")
    op.drop_table("goals", schema="goals")
    op.execute("DROP SCHEMA IF EXISTS goals")
