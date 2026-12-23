"""Phase 2R identity and execution security repair.

Revision ID: 0017_phase2r_security
Revises: 0016_phase14_budget
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0017_phase2r_security"
down_revision = "0016_phase14_budget"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_credentials",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "member_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("login_name", sa.String(80), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "member_id",
            name="uq_identity_auth_credential_member",
        ),
        sa.UniqueConstraint(
            "login_name",
            name="uq_identity_auth_credential_login",
        ),
        schema="identity",
    )
    op.create_index(
        "ix_identity_auth_credentials_member_id",
        "auth_credentials",
        ["member_id"],
        schema="identity",
    )

    op.create_table(
        "auth_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "member_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "token_hash",
            name="uq_identity_auth_session_token_hash",
        ),
        schema="identity",
    )
    op.create_index(
        "ix_identity_auth_sessions_member_id",
        "auth_sessions",
        ["member_id"],
        schema="identity",
    )
    op.create_index(
        "ix_identity_auth_sessions_expires_at",
        "auth_sessions",
        ["expires_at"],
        schema="identity",
    )

    op.create_table(
        "enrollment_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "member_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("login_name", sa.String(80), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column(
            "issued_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "token_hash",
            name="uq_identity_enrollment_token_hash",
        ),
        schema="identity",
    )
    op.create_index(
        "ix_identity_enrollment_tokens_member_id",
        "enrollment_tokens",
        ["member_id"],
        schema="identity",
    )
    op.create_index(
        "ix_identity_enrollment_tokens_expires_at",
        "enrollment_tokens",
        ["expires_at"],
        schema="identity",
    )

    op.create_table(
        "action_confirmations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "action_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("action.action_records.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "member_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("identity.members.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("action_digest", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "token_hash",
            name="uq_governance_action_confirmation_token_hash",
        ),
        schema="governance",
    )
    op.create_index(
        "ix_governance_action_confirmations_action_id",
        "action_confirmations",
        ["action_id"],
        schema="governance",
    )
    op.create_index(
        "ix_governance_action_confirmations_member_id",
        "action_confirmations",
        ["member_id"],
        schema="governance",
    )
    op.create_index(
        "ix_governance_action_confirmations_expires_at",
        "action_confirmations",
        ["expires_at"],
        schema="governance",
    )


def downgrade() -> None:
    op.drop_table("action_confirmations", schema="governance")
    op.drop_table("enrollment_tokens", schema="identity")
    op.drop_table("auth_sessions", schema="identity")
    op.drop_table("auth_credentials", schema="identity")
