import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.models import EventOutbox
from app.core.db.session import get_db
from app.domains.action.models import Tool
from app.domains.governance.consent import active_consent
from app.domains.governance.models import Permission
from app.domains.identity.models import Member
from app.domains.identity.service import ActorHeader, require_owner, resolve_actor

from .adapters.registry import get_adapter
from .device_commands import SUPPORTED_DEVICE_CONTROL_CAPABILITIES
from .device_registry import list_devices
from .fusion import fuse_classified_observations
from .health import apply_health
from .models import Device, DeviceCapability, DeviceHealthLog, DeviceObservationRecord

router = APIRouter(tags=["perception"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


class CapabilityInput(BaseModel):
    capability: str = Field(min_length=2, max_length=160, pattern=r"^[a-zA-Z0-9_.:-]+$")
    read_write: str = Field(default="read", pattern="^(read|write|both)$")
    risk_category: str = Field(default="low", pattern="^(low|medium|high|critical)$")
    metadata: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def writes_have_minimum_risk(self):
        if self.read_write in {"write", "both"} and self.risk_category == "low":
            raise ValueError("device write capabilities must be medium risk or higher")
        return self

    @field_validator("metadata")
    @classmethod
    def capability_metadata_is_bounded(cls, value: dict) -> dict:
        if len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) > 8_000:
            raise ValueError("capability metadata exceeds 8 KiB")
        return value


class DeviceRegistration(BaseModel):
    external_id: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=200)
    device_type: str = Field(min_length=1, max_length=80)
    adapter_name: str = Field(min_length=1, max_length=80)
    location: str | None = Field(default=None, max_length=200)
    metadata: dict = Field(default_factory=dict)
    capabilities: list[CapabilityInput] = Field(default_factory=list, max_length=100)

    @field_validator("metadata")
    @classmethod
    def device_metadata_is_bounded(cls, value: dict) -> dict:
        if len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) > 32_000:
            raise ValueError("device metadata exceeds 32 KiB")
        return value

    @model_validator(mode="after")
    def capabilities_are_unique(self):
        names = [item.capability for item in self.capabilities]
        if len(names) != len(set(names)):
            raise ValueError("device capabilities must be unique")
        return self


class HealthInput(BaseModel):
    status: str = Field(pattern="^(healthy|degraded|offline|unknown)$")
    details: str | None = Field(default=None, max_length=1000)


class ObservationInput(BaseModel):
    event_type: str = Field(min_length=2, max_length=160, pattern=r"^[a-zA-Z0-9_.:-]+$")
    modality: str = Field(default="structured", pattern="^(structured|text|audio|image|video|location)$")
    payload: dict
    confidence: float = Field(default=0.5, ge=0, le=1)
    observed_at: datetime | None = None

    @field_validator("payload")
    @classmethod
    def payload_is_bounded_json(cls, value: dict) -> dict:
        try:
            size = len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        except (TypeError, ValueError) as exc:
            raise ValueError("payload must be JSON serializable") from exc
        if size > 256_000:
            raise ValueError("observation payload exceeds 256 KiB")
        return value


class ClassificationInput(BaseModel):
    classification: str = Field(pattern="^(public|personal|sensitive|highly_sensitive)$")
    subject_member_id: uuid.UUID | None = None
    facts: dict = Field(max_length=100)
    confidence: float = Field(ge=0, le=1)

    @field_validator("facts")
    @classmethod
    def facts_are_bounded_json(cls, value: dict) -> dict:
        try:
            size = len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        except (TypeError, ValueError) as exc:
            raise ValueError("facts must be JSON serializable") from exc
        if size > 64_000:
            raise ValueError("classified facts exceed 64 KiB")
        return value


def _device_json(device: Device) -> dict:
    return {
        "id": str(device.id),
        "external_id": device.external_id,
        "name": device.name,
        "type": device.device_type,
        "adapter": device.adapter_name,
        "location": device.location,
        "capabilities": device.capabilities_json,
        "trust_level": device.trust_level,
        "trust_score": device.trust_score,
        "risk_multiplier": round(2.0 - device.trust_score, 2),
        "health_status": device.health_status,
        "last_seen_at": device.last_seen_at,
    }


async def _owned_device(db: AsyncSession, device_id: uuid.UUID, family_id: uuid.UUID) -> Device:
    row = await db.scalar(select(Device).where(Device.id == device_id, Device.family_id == family_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Device not found")
    return row


async def _ensure_device_capabilities(
    db: AsyncSession,
    *,
    actor: Member,
    device: Device,
    capabilities: list[CapabilityInput],
) -> None:
    merged = {entry.get("capability"): entry for entry in device.capabilities_json}
    for item in capabilities:
        value = item.model_dump(exclude={"metadata"}) | {"metadata": item.metadata}
        merged[item.capability] = value
        row = await db.scalar(
            select(DeviceCapability).where(
                DeviceCapability.device_id == device.id,
                DeviceCapability.capability == item.capability,
            )
        )
        if row is None:
            db.add(
                DeviceCapability(
                    device_id=device.id,
                    capability=item.capability,
                    read_write=item.read_write,
                    risk_category=item.risk_category,
                    metadata_json=item.metadata,
                )
            )
        else:
            row.read_write = item.read_write
            row.risk_category = item.risk_category
            row.metadata_json = item.metadata

        if (
            device.adapter_name in {"home_assistant", "computer_agent"}
            and item.read_write in {"write", "both"}
            and item.capability in SUPPORTED_DEVICE_CONTROL_CAPABILITIES
        ):
            tool_name = f"device.{item.capability}"
            tool = await db.scalar(
                select(Tool).where(Tool.name == tool_name, Tool.version == "1")
            )
            if tool is None:
                db.add(
                    Tool(
                        name=tool_name,
                        capability=item.capability,
                        category="device_control",
                        input_schema_json={"type": "object"},
                        output_schema_json={"type": "object"},
                        required_permission=item.capability,
                        risk_category=(
                            "irreversible-data-loss"
                            if item.capability == "computer.files.write"
                            else "physical"
                        ),
                        cost_estimate=0.0,
                        timeout_seconds=15,
                        reversible=item.capability
                        not in {"computer.files.write", "computer.shell.run"},
                        health="healthy",
                        version="1",
                    )
                )
            permission = await db.scalar(
                select(Permission).where(
                    Permission.member_id == actor.id,
                    Permission.capability == item.capability,
                    Permission.scope == "gate6",
                )
            )
            if permission is None:
                db.add(
                    Permission(
                        member_id=actor.id,
                        capability=item.capability,
                        scope="gate6",
                        granted_by=actor.id,
                    )
                )
    device.capabilities_json = list(merged.values())


@router.get("/devices")
async def devices(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = await list_devices(db, family_id=actor.family_id)
    return [_device_json(row) for row in rows]


@router.post("/devices", status_code=201)
async def register_device(body: DeviceRegistration, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    row = Device(
        family_id=actor.family_id,
        owner_id=actor.id,
        external_id=body.external_id,
        name=body.name,
        device_type=body.device_type,
        adapter_name=body.adapter_name,
        location=body.location,
        metadata_json=body.metadata,
        capabilities_json=[],
        trust_level="untrusted",
        trust_score=0.0,
        health_status="unknown",
    )
    db.add(row)
    await db.flush()
    await _ensure_device_capabilities(db, actor=actor, device=row, capabilities=body.capabilities)
    await db.commit()
    return _device_json(row)


@router.get("/devices/discover/{adapter_name}")
async def discover_devices(adapter_name: str, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    try:
        adapter = get_adapter(adapter_name)
        discovered = await adapter.discover()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        # Avoid returning adapter URLs, tokens, or raw third-party exception data.
        raise HTTPException(status_code=502, detail="Device discovery failed") from exc
    if len(discovered) > 1000:
        discovered = discovered[:1000]
    return {"adapter": adapter_name, "count": len(discovered), "devices": discovered}


@router.post("/devices/computer_agent/register", status_code=201)
async def register_local_computer_agent(db: DbSession, actor_header: ActorHeader = None):
    """Explicitly pair the configured local Computer Agent as an untrusted device."""
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    try:
        discovered = await get_adapter("computer_agent").discover()
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Computer Agent discovery failed") from exc
    if len(discovered) != 1:
        raise HTTPException(status_code=502, detail="Expected one local Computer Agent device")
    data = discovered[0]
    existing = await db.scalar(
        select(Device).where(
            Device.family_id == actor.family_id,
            Device.owner_id == actor.id,
            Device.adapter_name == "computer_agent",
            Device.external_id == data["external_id"],
        )
    )
    body = DeviceRegistration.model_validate(data)
    if existing is not None:
        existing.name = body.name
        existing.metadata_json = body.metadata
        await _ensure_device_capabilities(
            db, actor=actor, device=existing, capabilities=body.capabilities
        )
        await db.commit()
        return _device_json(existing)
    return await register_device(body, db, actor_header)


@router.get("/devices/{device_id}/capabilities")
async def device_capabilities(device_id: uuid.UUID, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    await _owned_device(db, device_id, actor.family_id)
    rows = await db.scalars(
        select(DeviceCapability)
        .where(DeviceCapability.device_id == device_id)
        .order_by(DeviceCapability.capability)
    )
    return [
        {
            "capability": r.capability,
            "read_write": r.read_write,
            "risk_category": r.risk_category,
            "metadata": r.metadata_json,
        }
        for r in rows
    ]


@router.get("/devices/{device_id}/health")
async def device_health(device_id: uuid.UUID, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    device = await _owned_device(db, device_id, actor.family_id)
    rows = await db.scalars(
        select(DeviceHealthLog)
        .where(DeviceHealthLog.device_id == device_id)
        .order_by(DeviceHealthLog.checked_at.desc())
        .limit(50)
    )
    return {
        "status": device.health_status,
        "trust_level": device.trust_level,
        "trust_score": device.trust_score,
        "last_seen_at": device.last_seen_at,
        "history": [{"status": r.status, "details": r.details, "checked_at": r.checked_at} for r in rows],
    }


@router.post("/devices/{device_id}/health", status_code=201)
async def record_device_health(
    device_id: uuid.UUID, body: HealthInput, db: DbSession, actor_header: ActorHeader = None
):
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    device = await _owned_device(db, device_id, actor.family_id)
    apply_health(device, body.status)
    db.add(DeviceHealthLog(device_id=device.id, status=body.status, details=body.details))
    await db.commit()
    return {
        "device_id": str(device.id),
        "status": device.health_status,
        "trust_level": device.trust_level,
        "trust_score": device.trust_score,
    }


@router.post("/devices/{device_id}/observations", status_code=202)
async def ingest_observation(
    device_id: uuid.UUID, body: ObservationInput, db: DbSession, actor_header: ActorHeader = None
):
    actor = await resolve_actor(db, actor_header)
    device = await _owned_device(db, device_id, actor.family_id)
    record = DeviceObservationRecord(
        family_id=actor.family_id,
        device_id=device.id,
        event_type=body.event_type,
        modality=body.modality,
        raw_payload=body.payload,
        confidence=body.confidence,
        status="raw",
        observed_at=body.observed_at or datetime.now(timezone.utc),
    )
    db.add(record)
    await db.commit()
    return {
        "observation_id": str(record.id),
        "status": "raw_pending_classification",
        "forwarded_to_memory": False,
    }


@router.post("/observations/{observation_id}/classify")
async def classify_observation(
    observation_id: uuid.UUID,
    body: ClassificationInput,
    request: Request,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    row = await db.scalar(
        select(DeviceObservationRecord)
        .where(
            DeviceObservationRecord.id == observation_id, DeviceObservationRecord.family_id == actor.family_id
        )
        .with_for_update()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Observation not found")
    if row.status != "raw":
        raise HTTPException(status_code=409, detail="Observation is already classified or rejected")
    consent_granted = False
    if body.classification in {"personal", "sensitive", "highly_sensitive"}:
        if body.subject_member_id is None:
            raise HTTPException(
                status_code=403, detail="Sensitive observations require an identified consenting subject"
            )
        subject = await db.scalar(
            select(Member).where(Member.id == body.subject_member_id, Member.family_id == actor.family_id)
        )
        if subject is None:
            raise HTTPException(status_code=403, detail="Observation subject is outside the owner's family")
        if (
            subject.id != actor.id
            and await active_consent(db, subject.id, actor.id, f"device_observation:{row.device_id}") is None
        ):
            raise HTTPException(status_code=403, detail="Active subject consent is required")
        consent_granted = True
    if body.classification == "highly_sensitive" and row.modality in {"audio", "image", "video", "location"}:
        raise HTTPException(
            status_code=403, detail="Highly sensitive media/location cannot enter shared event flow"
        )
    row.classified_payload = body.facts
    row.subject_member_id = body.subject_member_id
    row.privacy_classification = body.classification
    row.consent_granted = consent_granted
    row.confidence = body.confidence
    row.status = "classified"
    correlation_raw = getattr(request.state, "correlation_id", None)
    try:
        correlation_id = uuid.UUID(str(correlation_raw))
    except (ValueError, TypeError):
        correlation_id = uuid.uuid4()
    db.add(
        EventOutbox(
            event_type="perception.observation.classified.v1",
            correlation_id=correlation_id,
            status="pending",
            payload={
                "observation_id": str(row.id),
                "device_id": str(row.device_id),
                "family_id": str(row.family_id),
                "subject_member_id": str(row.subject_member_id) if row.subject_member_id else None,
                "event_type": row.event_type,
                "modality": row.modality,
                "facts": body.facts,
                "privacy_classification": body.classification,
                "confidence": body.confidence,
                "observed_at": row.observed_at.isoformat(),
            },
        )
    )
    await db.commit()
    return {
        "observation_id": str(row.id),
        "status": "classified",
        "event_queued": True,
        "raw_payload_forwarded": False,
    }


@router.get("/observations/fusion")
async def observation_fusion(
    db: DbSession,
    actor_header: ActorHeader = None,
    limit: int = 100,
    window_minutes: int = 15,
):
    actor = await resolve_actor(db, actor_header)
    window_minutes = min(max(window_minutes, 1), 1440)
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=window_minutes)
    rows = await db.scalars(
        select(DeviceObservationRecord)
        .where(
            DeviceObservationRecord.family_id == actor.family_id,
            DeviceObservationRecord.status == "classified",
            DeviceObservationRecord.observed_at >= cutoff,
        )
        .order_by(DeviceObservationRecord.observed_at.desc())
        .limit(min(max(limit, 1), 500))
    )
    visible_rows = []
    for row in rows:
        if row.privacy_classification == "public" or row.subject_member_id == actor.id:
            visible_rows.append(row)
            continue
        if row.subject_member_id and await active_consent(
            db, row.subject_member_id, actor.id, f"device_observation:{row.device_id}"
        ):
            visible_rows.append(row)
    result = fuse_classified_observations(visible_rows)
    result["window_minutes"] = window_minutes
    return result
