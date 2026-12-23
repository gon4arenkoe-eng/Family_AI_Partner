import uuid
from datetime import datetime
from typing import ClassVar

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.base import Base


class Device(Base):
    __tablename__ = "devices"
    __table_args__: ClassVar[tuple] = (
        UniqueConstraint(
            "family_id", "adapter_name", "external_id", name="uq_device_family_adapter_external"
        ),
        {"schema": "action"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    family_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.families.id"), nullable=True
    )
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=True
    )
    external_id: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    name: Mapped[str] = mapped_column(String(200), nullable=False, default="Unnamed device")
    device_type: Mapped[str] = mapped_column(String(80), nullable=False)
    adapter_name: Mapped[str] = mapped_column(String(80), nullable=False, default="manual")
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    capabilities_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    trust_level: Mapped[str] = mapped_column(String(40), nullable=False, default="untrusted")
    trust_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    health_status: Mapped[str] = mapped_column(String(40), nullable=False, default="unknown")
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DeviceCapability(Base):
    __tablename__ = "device_capabilities"
    __table_args__: ClassVar[tuple] = (
        UniqueConstraint("device_id", "capability", name="uq_device_capability"),
        {"schema": "action"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("action.devices.id", ondelete="CASCADE"), nullable=False
    )
    capability: Mapped[str] = mapped_column(String(160), nullable=False)
    read_write: Mapped[str] = mapped_column(String(8), nullable=False, default="read")
    risk_category: Mapped[str] = mapped_column(String(40), nullable=False, default="low")
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class DeviceHealthLog(Base):
    __tablename__ = "device_health_log"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "action"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("action.devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DeviceObservationRecord(Base):
    __tablename__ = "device_observations"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "action"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    family_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.families.id"), nullable=False
    )
    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("action.devices.id", ondelete="CASCADE"), nullable=False
    )
    subject_member_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.members.id"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(160), nullable=False)
    modality: Mapped[str] = mapped_column(String(32), nullable=False, default="structured")
    raw_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    classified_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    privacy_classification: Mapped[str | None] = mapped_column(String(32), nullable=True)
    consent_granted: Mapped[bool] = mapped_column(nullable=False, default=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="raw")
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
