"""phase 8 learning, error and feedback

Revision ID: 0009_phase8
Revises: 0008_phase7
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009_phase8"
down_revision = "0008_phase7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS learning")
    uuid_t = postgresql.UUID(as_uuid=True)

    op.create_table(
        "expected_vs_actual",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("owner_id", uuid_t, sa.ForeignKey("identity.members.id"), nullable=False),
        sa.Column("capability", sa.String(160), nullable=False),
        sa.Column("decision_ref", sa.String(255)),
        sa.Column("action_ref", sa.String(255)),
        sa.Column("expected_outcome_json", sa.JSON(), nullable=False),
        sa.Column("actual_outcome_json", sa.JSON(), nullable=False),
        sa.Column("deviation_score", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("deviation_score >= 0 AND deviation_score <= 1", name="ck_learning_deviation"),
        schema="learning",
    )
    op.create_index("ix_learning_expected_owner", "expected_vs_actual", ["owner_id"], schema="learning")
    op.create_index("ix_learning_expected_capability", "expected_vs_actual", ["capability"], schema="learning")

    op.create_table(
        "errors",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("owner_id", uuid_t, sa.ForeignKey("identity.members.id"), nullable=False),
        sa.Column("expected_vs_actual_id", uuid_t, sa.ForeignKey("learning.expected_vs_actual.id"), nullable=False),
        sa.Column("source_ref", sa.String(255), nullable=False),
        sa.Column("category", sa.String(120), nullable=False),
        sa.Column("root_cause_hypothesis", sa.Text(), nullable=False),
        sa.Column("required_question", sa.Text(), nullable=False),
        sa.Column("severity", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("severity >= 0 AND severity <= 1", name="ck_learning_error_severity"),
        schema="learning",
    )
    op.create_index("ix_learning_errors_owner", "errors", ["owner_id"], schema="learning")

    op.create_table(
        "hypotheses",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("owner_id", uuid_t, sa.ForeignKey("identity.members.id"), nullable=False),
        sa.Column("source_error_id", uuid_t, sa.ForeignKey("learning.errors.id")),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("mechanism", sa.Text(), nullable=False),
        sa.Column("predicted_effect_json", sa.JSON(), nullable=False),
        sa.Column("scope_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("uncertainty", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("value_of_information", sa.Float(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(40), nullable=False, server_default="proposed"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('proposed','testing','validated','rejected')", name="ck_learning_hypothesis_status"),
        sa.CheckConstraint("uncertainty >= 0 AND uncertainty <= 1", name="ck_learning_hypothesis_uncertainty"),
        schema="learning",
    )
    op.create_index("ix_learning_hypotheses_owner", "hypotheses", ["owner_id"], schema="learning")

    op.create_table(
        "experiments",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("owner_id", uuid_t, sa.ForeignKey("identity.members.id"), nullable=False),
        sa.Column("hypothesis_id", uuid_t, sa.ForeignKey("learning.hypotheses.id"), nullable=False),
        sa.Column("control_group_def_json", sa.JSON(), nullable=False),
        sa.Column("treatment_group_def_json", sa.JSON(), nullable=False),
        sa.Column("metrics_json", sa.JSON(), nullable=False),
        sa.Column("objective_weights_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("mode", sa.String(20), nullable=False, server_default="offline"),
        sa.Column("status", sa.String(40), nullable=False, server_default="planned"),
        sa.Column("result_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("significance", sa.Float(), nullable=False, server_default="0"),
        sa.Column("start_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('planned','running','completed','validated','rejected')", name="ck_learning_experiment_status"),
        sa.CheckConstraint("significance >= 0 AND significance <= 1", name="ck_learning_experiment_significance"),
        schema="learning",
    )
    op.create_index("ix_learning_experiments_owner", "experiments", ["owner_id"], schema="learning")

    op.create_table(
        "learned_rules",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("owner_id", uuid_t, sa.ForeignKey("identity.members.id"), nullable=False),
        sa.Column("hypothesis_id", uuid_t, sa.ForeignKey("learning.hypotheses.id"), nullable=False),
        sa.Column("experiment_id", uuid_t, sa.ForeignKey("learning.experiments.id"), nullable=False),
        sa.Column("capability", sa.String(160), nullable=False),
        sa.Column("rule_definition_json", sa.JSON(), nullable=False),
        sa.Column("scope_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("status", sa.String(40), nullable=False, server_default="experimental"),
        sa.Column("activated_at", sa.DateTime(timezone=True)),
        sa.Column("deactivated_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('experimental','validated','active','deprecated')", name="ck_learning_rule_status"),
        schema="learning",
    )
    op.create_index("ix_learning_rules_owner", "learned_rules", ["owner_id"], schema="learning")
    op.create_index("ix_learning_rules_capability", "learned_rules", ["capability"], schema="learning")

    op.create_table(
        "rule_transitions",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("rule_id", uuid_t, sa.ForeignKey("learning.learned_rules.id"), nullable=False),
        sa.Column("actor_id", uuid_t, sa.ForeignKey("identity.members.id"), nullable=False),
        sa.Column("from_status", sa.String(40), nullable=False),
        sa.Column("to_status", sa.String(40), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="learning",
    )

    op.create_table(
        "feedback_signals",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("owner_id", uuid_t, sa.ForeignKey("identity.members.id"), nullable=False),
        sa.Column("decision_ref", sa.String(255)),
        sa.Column("source_ref", sa.String(255), nullable=False),
        sa.Column("signal_type", sa.String(40), nullable=False),
        sa.Column("domain", sa.String(120), nullable=False, server_default="general"),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("value >= -1 AND value <= 1", name="ck_learning_feedback_value"),
        sa.UniqueConstraint("owner_id", "source_ref", "signal_type", name="uq_learning_feedback_source"),
        schema="learning",
    )
    op.create_index("ix_learning_feedback_owner", "feedback_signals", ["owner_id"], schema="learning")

    op.create_table(
        "metric_observations",
        sa.Column("id", uuid_t, primary_key=True),
        sa.Column("owner_id", uuid_t, sa.ForeignKey("identity.members.id"), nullable=False),
        sa.Column("capability", sa.String(160), nullable=False),
        sa.Column("rule_id", uuid_t, sa.ForeignKey("learning.learned_rules.id")),
        sa.Column("phase", sa.String(20), nullable=False),
        sa.Column("metrics_json", sa.JSON(), nullable=False),
        sa.Column("sample_size", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("sample_size > 0", name="ck_learning_metric_sample_size"),
        schema="learning",
    )
    op.create_index("ix_learning_metrics_owner", "metric_observations", ["owner_id"], schema="learning")
    op.create_index("ix_learning_metrics_capability", "metric_observations", ["capability"], schema="learning")

    op.execute("""
    CREATE OR REPLACE FUNCTION learning.enforce_rule_transition()
    RETURNS trigger AS $$
    BEGIN
      IF NEW.status = OLD.status THEN RETURN NEW; END IF;
      IF OLD.status = 'experimental' AND NEW.status = 'validated' THEN RETURN NEW; END IF;
      IF OLD.status = 'validated' AND NEW.status = 'active' THEN RETURN NEW; END IF;
      IF OLD.status = 'active' AND NEW.status = 'deprecated' THEN RETURN NEW; END IF;
      RAISE EXCEPTION 'invalid learned rule transition: % -> %', OLD.status, NEW.status;
    END;
    $$ LANGUAGE plpgsql
    """)
    op.execute("""
    CREATE TRIGGER trg_learning_rule_transition
    BEFORE UPDATE OF status ON learning.learned_rules
    FOR EACH ROW EXECUTE FUNCTION learning.enforce_rule_transition()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_learning_rule_transition ON learning.learned_rules")
    op.execute("DROP FUNCTION IF EXISTS learning.enforce_rule_transition()")
    for table in ["metric_observations", "feedback_signals", "rule_transitions", "learned_rules", "experiments", "hypotheses", "errors", "expected_vs_actual"]:
        op.drop_table(table, schema="learning")
    op.execute("DROP SCHEMA IF EXISTS learning")

