"""Universal device registry, capabilities, health, and gated observations.

Revision ID: 0015_phase13
Revises: 0014_phase12_lifecycle
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0015_phase13"
down_revision = "0014_phase12_lifecycle"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "devices", sa.Column("family_id", postgresql.UUID(as_uuid=True), nullable=True), schema="action"
    )
    op.add_column(
        "devices", sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=True), schema="action"
    )
    op.add_column(
        "devices",
        sa.Column("external_id", sa.String(255), nullable=False, server_default=""),
        schema="action",
    )
    op.add_column(
        "devices",
        sa.Column("name", sa.String(200), nullable=False, server_default="Unnamed device"),
        schema="action",
    )
    op.add_column(
        "devices",
        sa.Column("adapter_name", sa.String(80), nullable=False, server_default="manual"),
        schema="action",
    )
    op.add_column("devices", sa.Column("location", sa.String(200), nullable=True), schema="action")
    op.add_column(
        "devices",
        sa.Column("metadata_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        schema="action",
    )
    op.add_column(
        "devices", sa.Column("trust_score", sa.Float(), nullable=False, server_default="0"), schema="action"
    )
    op.add_column(
        "devices", sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True), schema="action"
    )
    op.create_foreign_key(
        "fk_device_family",
        "devices",
        "families",
        ["family_id"],
        ["id"],
        source_schema="action",
        referent_schema="identity",
    )
    op.create_foreign_key(
        "fk_device_owner",
        "devices",
        "members",
        ["owner_id"],
        ["id"],
        source_schema="action",
        referent_schema="identity",
    )
    op.create_unique_constraint(
        "uq_device_family_adapter_external",
        "devices",
        ["family_id", "adapter_name", "external_id"],
        schema="action",
    )
    op.create_check_constraint(
        "ck_device_trust_score", "devices", "trust_score >= 0 AND trust_score <= 1", schema="action"
    )
    op.create_index("ix_devices_family_id", "devices", ["family_id"], schema="action")
    op.create_index("ix_devices_owner_id", "devices", ["owner_id"], schema="action")

    op.create_table(
        "device_capabilities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("device_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("capability", sa.String(160), nullable=False),
        sa.Column("read_write", sa.String(8), nullable=False, server_default="read"),
        sa.Column("risk_category", sa.String(40), nullable=False, server_default="low"),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.ForeignKeyConstraint(
            ["device_id"], ["action.devices.id"], ondelete="CASCADE", name="fk_device_capability_device"
        ),
        sa.UniqueConstraint("device_id", "capability", name="uq_device_capability"),
        sa.CheckConstraint("read_write IN ('read','write','both')", name="ck_device_capability_access"),
        sa.CheckConstraint(
            "risk_category IN ('low','medium','high','critical')", name="ck_device_capability_risk"
        ),
        schema="action",
    )
    op.create_index("ix_device_capabilities_device_id", "device_capabilities", ["device_id"], schema="action")
    op.execute("""
        INSERT INTO action.device_capabilities
            (id, device_id, capability, read_write, risk_category, metadata_json)
        SELECT gen_random_uuid(), d.id,
            CASE WHEN jsonb_typeof(c.value) = 'string' THEN trim('"' FROM c.value::text)
                 ELSE COALESCE(c.value->>'capability', c.value->>'name') END,
            CASE WHEN c.value->>'read_write' IN ('read','write','both') THEN c.value->>'read_write' ELSE 'read' END,
            CASE WHEN c.value->>'risk_category' IN ('low','medium','high','critical') THEN c.value->>'risk_category' ELSE 'low' END,
            CASE WHEN jsonb_typeof(c.value) = 'object' THEN COALESCE(c.value->'metadata', '{}'::jsonb) ELSE '{}'::jsonb END
        FROM action.devices d
        CROSS JOIN LATERAL jsonb_array_elements(d.capabilities_json::jsonb) AS c(value)
        WHERE jsonb_typeof(d.capabilities_json::jsonb) = 'array'
          AND CASE WHEN jsonb_typeof(c.value) = 'string' THEN trim('"' FROM c.value::text)
                   ELSE COALESCE(c.value->>'capability', c.value->>'name') END IS NOT NULL
        ON CONFLICT (device_id, capability) DO NOTHING
    """)

    op.create_table(
        "device_health_log",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("device_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["device_id"], ["action.devices.id"], ondelete="CASCADE", name="fk_device_health_device"
        ),
        schema="action",
    )
    op.create_index("ix_device_health_log_device_id", "device_health_log", ["device_id"], schema="action")

    op.create_table(
        "device_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("family_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("device_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject_member_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(160), nullable=False),
        sa.Column("modality", sa.String(32), nullable=False, server_default="structured"),
        sa.Column("raw_payload", postgresql.JSONB(), nullable=False),
        sa.Column("classified_payload", postgresql.JSONB(), nullable=True),
        sa.Column("privacy_classification", sa.String(32), nullable=True),
        sa.Column("consent_granted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(24), nullable=False, server_default="raw"),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["family_id"], ["identity.families.id"], name="fk_device_observation_family"),
        sa.ForeignKeyConstraint(
            ["subject_member_id"], ["identity.members.id"], name="fk_device_observation_subject"
        ),
        sa.ForeignKeyConstraint(
            ["device_id"], ["action.devices.id"], ondelete="CASCADE", name="fk_device_observation_device"
        ),
        sa.CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_device_observation_confidence"),
        sa.CheckConstraint("status IN ('raw','classified','rejected')", name="ck_device_observation_status"),
        sa.CheckConstraint(
            "privacy_classification IS NULL OR privacy_classification IN ('public','personal','sensitive','highly_sensitive')",
            name="ck_device_observation_privacy",
        ),
        schema="action",
    )
    op.create_index("ix_device_observations_family_id", "device_observations", ["family_id"], schema="action")
    op.create_index("ix_device_observations_device_id", "device_observations", ["device_id"], schema="action")
    op.create_index("ix_device_observations_status", "device_observations", ["status"], schema="action")


def downgrade() -> None:
    op.drop_table("device_observations", schema="action")
    op.drop_table("device_health_log", schema="action")
    op.drop_table("device_capabilities", schema="action")
    op.drop_index("ix_devices_owner_id", table_name="devices", schema="action")
    op.drop_index("ix_devices_family_id", table_name="devices", schema="action")
    op.drop_constraint("ck_device_trust_score", "devices", schema="action", type_="check")
    op.drop_constraint("uq_device_family_adapter_external", "devices", schema="action", type_="unique")
    op.drop_constraint("fk_device_owner", "devices", schema="action", type_="foreignkey")
    op.drop_constraint("fk_device_family", "devices", schema="action", type_="foreignkey")
    for column in (
        "last_seen_at",
        "trust_score",
        "metadata_json",
        "location",
        "adapter_name",
        "name",
        "external_id",
        "owner_id",
        "family_id",
    ):
        op.drop_column("devices", column, schema="action")
