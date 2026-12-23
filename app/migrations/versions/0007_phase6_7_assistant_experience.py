"""phase 6.7 assistant experience

Revision ID: 0007_phase6_7
Revises: 0006_phase6
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0007_phase6_7"
down_revision = "0006_phase6"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA IF NOT EXISTS assistant")

    op.create_table(
        "chat_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False, server_default="chat"),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["owner_id"], ["identity.members.id"]),
        schema="assistant",
    )
    op.create_index("ix_assistant_chat_owner", "chat_messages", ["owner_id"], schema="assistant")
    op.create_index("ix_assistant_chat_created", "chat_messages", ["created_at"], schema="assistant")

    op.create_table(
        "attachments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("media_type", sa.String(length=160), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("content_text", sa.Text(), nullable=True),
        sa.Column("content_base64", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["owner_id"], ["identity.members.id"]),
        schema="assistant",
    )
    op.create_index("ix_assistant_attachment_owner", "attachments", ["owner_id"], schema="assistant")
    op.create_index("ix_assistant_attachment_created", "attachments", ["created_at"], schema="assistant")


def downgrade():
    op.drop_index("ix_assistant_attachment_created", table_name="attachments", schema="assistant")
    op.drop_index("ix_assistant_attachment_owner", table_name="attachments", schema="assistant")
    op.drop_table("attachments", schema="assistant")
    op.drop_index("ix_assistant_chat_created", table_name="chat_messages", schema="assistant")
    op.drop_index("ix_assistant_chat_owner", table_name="chat_messages", schema="assistant")
    op.drop_table("chat_messages", schema="assistant")
    op.execute("DROP SCHEMA IF EXISTS assistant")
