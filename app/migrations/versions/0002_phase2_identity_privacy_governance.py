"""Phase 2 identity, privacy and governance.

Revision ID: 0002_phase2
Revises: 0001_phase1
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_phase2"
down_revision = "0001_phase1"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA IF NOT EXISTS identity")
    op.execute("CREATE SCHEMA IF NOT EXISTS governance")
    role = postgresql.ENUM("owner", "adult", "teen", "child", "guest", name="member_role", schema="identity", create_type=False)
    visibility = postgresql.ENUM("private", "shared_partner", "shared_family", "public_to_agent", name="visibility_level", schema="identity", create_type=False)
    effect = postgresql.ENUM("allow", "deny", "require_confirmation", name="governance_effect", schema="governance", create_type=False)
    decision_effect = postgresql.ENUM("allow", "deny", "require_confirmation", name="governance_decision_effect", schema="governance", create_type=False)
    role.create(op.get_bind(), checkfirst=True); visibility.create(op.get_bind(), checkfirst=True); effect.create(op.get_bind(), checkfirst=True); decision_effect.create(op.get_bind(), checkfirst=True)
    op.create_table("families", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), schema="identity")
    op.create_table("members", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("family_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("identity.families.id"), nullable=False), sa.Column("role", role, nullable=False), sa.Column("profile", postgresql.JSONB(), nullable=False, server_default="{}"), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), schema="identity")
    op.create_index("ix_identity_members_family_id", "members", ["family_id"], schema="identity")
    op.create_table("privacy_domains", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("member_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("identity.members.id"), nullable=False), sa.Column("domain_key", sa.String(160), nullable=False), sa.Column("visibility_level", visibility, nullable=False, server_default="private"), sa.UniqueConstraint("member_id", "domain_key", name="uq_privacy_domain_member_key"), schema="identity")
    op.create_table("consents", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("subject_member_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("identity.members.id"), nullable=False), sa.Column("granted_to", postgresql.UUID(as_uuid=True), sa.ForeignKey("identity.members.id"), nullable=False), sa.Column("scope", sa.String(255), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True)), sa.Column("revocable", sa.Boolean(), nullable=False, server_default=sa.true()), sa.Column("one_time", sa.Boolean(), nullable=False, server_default=sa.false()), sa.Column("consumed_at", sa.DateTime(timezone=True)), sa.Column("revoked_at", sa.DateTime(timezone=True)), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), schema="governance")
    op.create_table("permissions", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("member_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("identity.members.id"), nullable=False), sa.Column("capability", sa.String(160), nullable=False), sa.Column("scope", sa.String(255), nullable=False), sa.Column("granted_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("identity.members.id"), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True)), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), schema="governance")
    op.create_table("capability_tokens", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("member_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("identity.members.id"), nullable=False), sa.Column("capability", sa.String(160), nullable=False), sa.Column("constraints_json", postgresql.JSONB(), nullable=False, server_default="{}"), sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False), sa.Column("issued_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("identity.members.id"), nullable=False), schema="governance")
    op.create_table("governance_policies", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("name", sa.String(200), nullable=False), sa.Column("priority", sa.Integer(), nullable=False, server_default="100"), sa.Column("condition_json", postgresql.JSONB(), nullable=False, server_default="{}"), sa.Column("effect", effect, nullable=False), sa.Column("version", sa.Integer(), nullable=False, server_default="1"), sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), schema="governance")
    op.create_table("risk_assessments", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("action_ref", sa.String(255), nullable=False), sa.Column("risk_category", sa.String(80), nullable=False), sa.Column("risk_level", sa.String(20), nullable=False), sa.Column("blast_radius", sa.String(40), nullable=False), sa.Column("reversibility", sa.String(40), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), schema="governance")
    op.create_table("governance_decisions", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("action_ref", sa.String(255), nullable=False), sa.Column("decision", decision_effect, nullable=False), sa.Column("policy_refs", postgresql.ARRAY(sa.String()), nullable=False, server_default="{}"), sa.Column("risk_ref", postgresql.UUID(as_uuid=True), sa.ForeignKey("governance.risk_assessments.id"), nullable=False), sa.Column("actor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("identity.members.id"), nullable=False), sa.Column("previous_decision_id", postgresql.UUID(as_uuid=True)), sa.Column("rationale", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), schema="governance")
    op.create_table("data_lineage", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("data_object_ref", sa.String(255), nullable=False), sa.Column("source", sa.String(255), nullable=False), sa.Column("derived_from", postgresql.ARRAY(sa.String()), nullable=False, server_default="{}"), sa.Column("transformation", sa.String(255), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), schema="governance")
    op.create_table("emergency_stops", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("triggered_by", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("scope", sa.String(160), nullable=False, server_default="all"), sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()), sa.Column("triggered_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.Column("released_at", sa.DateTime(timezone=True)), schema="core_immutable")
    op.execute("REVOKE UPDATE, DELETE ON governance.risk_assessments FROM PUBLIC")
    op.execute("REVOKE UPDATE, DELETE ON governance.governance_decisions FROM PUBLIC")


def downgrade():
    for table, schema in [("emergency_stops","core_immutable"),("data_lineage","governance"),("governance_decisions","governance"),("risk_assessments","governance"),("governance_policies","governance"),("capability_tokens","governance"),("permissions","governance"),("consents","governance"),("privacy_domains","identity"),("members","identity"),("families","identity")]:
        op.drop_table(table, schema=schema)
