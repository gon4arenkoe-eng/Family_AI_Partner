"""phase 9 independent validation

Revision ID: 0010_phase9
Revises: 0009_phase8
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010_phase9"
down_revision = "0009_phase8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS validation")
    uuid_t = postgresql.UUID(as_uuid=True)

    op.create_table(
        "change_candidates",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("owner_id", uuid_t, sa.ForeignKey("identity.members.id"), nullable=False),
        sa.Column("creator_component", sa.String(160), nullable=False),
        sa.Column("change_type", sa.String(80), nullable=False),
        sa.Column("target", sa.String(255), nullable=False),
        sa.Column("baseline_ref", sa.String(255), nullable=False),
        sa.Column("candidate_ref", sa.String(255), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("reversible", sa.Boolean(), nullable=False),
        sa.Column("touches_immutable_core", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("risk_score >= 0 AND risk_score <= 1", name="ck_validation_candidate_risk"),
        sa.CheckConstraint(
            "status IN ('candidate','validating','rejected','approved','shadow','canary','parallel','production','rolled_back')",
            name="ck_validation_candidate_status",
        ),
        schema="validation",
    )
    op.create_index("ix_validation_candidates_owner", "change_candidates", ["owner_id"], schema="validation")

    op.create_table(
        "validation_runs",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("candidate_id", uuid_t, sa.ForeignKey("validation.change_candidates.id"), nullable=False),
        sa.Column("validator_component", sa.String(160), nullable=False),
        sa.Column("validator_kind", sa.String(80), nullable=False),
        sa.Column("baseline_metrics_json", sa.JSON(), nullable=False),
        sa.Column("candidate_metrics_json", sa.JSON(), nullable=False),
        sa.Column("dimensions_json", sa.JSON(), nullable=False),
        sa.Column("reasons_json", sa.JSON(), nullable=False),
        sa.Column("aggregate_score", sa.Float(), nullable=False),
        sa.Column("regression_detected", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('passed','failed','inconclusive')", name="ck_validation_run_status"),
        sa.CheckConstraint("aggregate_score >= 0 AND aggregate_score <= 1", name="ck_validation_run_score"),
        schema="validation",
    )
    op.create_index("ix_validation_runs_candidate", "validation_runs", ["candidate_id"], schema="validation")

    op.create_table(
        "canary_deployments",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("candidate_id", uuid_t, sa.ForeignKey("validation.change_candidates.id"), nullable=False),
        sa.Column("mode", sa.String(40), nullable=False),
        sa.Column("traffic_fraction", sa.Float(), nullable=False),
        sa.Column("incident_count", sa.Integer(), nullable=False),
        sa.Column("metrics_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("mode IN ('shadow','canary','parallel','production')", name="ck_validation_deployment_mode"),
        sa.CheckConstraint("status IN ('running','completed','failed','rolled_back')", name="ck_validation_deployment_status"),
        sa.CheckConstraint("traffic_fraction >= 0 AND traffic_fraction <= 1", name="ck_validation_traffic_fraction"),
        schema="validation",
    )
    op.create_index("ix_validation_deployments_candidate", "canary_deployments", ["candidate_id"], schema="validation")

    op.create_table(
        "rollback_log",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("candidate_id", uuid_t, sa.ForeignKey("validation.change_candidates.id"), nullable=False),
        sa.Column("actor_id", uuid_t, sa.ForeignKey("identity.members.id"), nullable=False),
        sa.Column("from_status", sa.String(40), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("restored_ref", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="validation",
    )
    op.create_index("ix_validation_rollback_candidate", "rollback_log", ["candidate_id"], schema="validation")

    op.execute("""
    CREATE OR REPLACE FUNCTION validation.enforce_independent_validator()
    RETURNS trigger AS $$
    DECLARE creator text;
    BEGIN
      SELECT creator_component INTO creator
      FROM validation.change_candidates
      WHERE id = NEW.candidate_id;
      IF lower(creator) = lower(NEW.validator_component) THEN
        RAISE EXCEPTION 'creator component cannot validate its own candidate';
      END IF;
      RETURN NEW;
    END;
    $$ LANGUAGE plpgsql
    """)
    op.execute("""
    CREATE TRIGGER trg_independent_validator
    BEFORE INSERT OR UPDATE OF validator_component ON validation.validation_runs
    FOR EACH ROW EXECUTE FUNCTION validation.enforce_independent_validator()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_independent_validator ON validation.validation_runs")
    op.execute("DROP FUNCTION IF EXISTS validation.enforce_independent_validator()")
    op.drop_table("rollback_log", schema="validation")
    op.drop_table("canary_deployments", schema="validation")
    op.drop_table("validation_runs", schema="validation")
    op.drop_table("change_candidates", schema="validation")
    op.execute("DROP SCHEMA IF EXISTS validation")
