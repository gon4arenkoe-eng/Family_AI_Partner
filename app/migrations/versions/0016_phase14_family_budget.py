"""Family budgets, manually recorded expenses, and forecasts.

Revision ID: 0016_phase14_budget
Revises: 0015_phase13
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0016_phase14_budget"
down_revision = "0015_phase13"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS economic")
    op.create_table(
        "budgets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "family_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.families.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("identity.members.id"), nullable=False
        ),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("category", sa.String(80), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("family_id", "month", "category", "currency", name="uq_economic_budget_scope"),
        sa.CheckConstraint("amount_minor > 0", name="ck_economic_budget_amount_positive"),
        schema="economic",
    )
    op.create_index("ix_economic_budgets_family_id", "budgets", ["family_id"], schema="economic")
    op.create_table(
        "expenses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "family_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.families.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("identity.members.id"), nullable=False
        ),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("category", sa.String(80), nullable=False),
        sa.Column("description", sa.String(240), nullable=False, server_default=""),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column("recurring_day", sa.Integer(), nullable=True),
        sa.Column("recurring_until", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("amount_minor > 0", name="ck_economic_expense_amount_positive"),
        sa.CheckConstraint(
            "recurring_day IS NULL OR recurring_day BETWEEN 1 AND 31",
            name="ck_economic_expense_recurring_day",
        ),
        schema="economic",
    )
    op.create_index("ix_economic_expenses_family_id", "expenses", ["family_id"], schema="economic")
    op.create_index(
        "ix_economic_expense_family_date", "expenses", ["family_id", "occurred_on"], schema="economic"
    )


def downgrade() -> None:
    op.drop_table("expenses", schema="economic")
    op.drop_table("budgets", schema="economic")
    op.execute("DROP SCHEMA IF EXISTS economic")
