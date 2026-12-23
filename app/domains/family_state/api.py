import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.session import get_db
from app.domains.identity.models import Role
from app.domains.identity.service import ActorHeader, resolve_actor
from app.domains.privacy.policy_engine import may_read

from .engine import family_state_for_actor
from .models import FamilyLoadSignal, FamilyRitual, Relationship, ResponsibilityAssignment
from .service import (
    ensure_dynamics_memory_ref,
    ensure_relationship_write_allowed,
    ensure_signal_source,
    ensure_signal_write_allowed,
    get_relationship,
    member_in_family,
    signal_payload,
)

router = APIRouter(prefix="/family", tags=["family-state"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


class RelationshipCreate(BaseModel):
    member_a_id: uuid.UUID
    member_b_id: uuid.UUID
    relationship_type: str = Field(min_length=1, max_length=80)
    status: str = Field(default="active", min_length=1, max_length=40)
    source_type: str = Field(default="explicit", min_length=1, max_length=40)
    confidence: float = Field(default=1.0, ge=0, le=1)
    evidence_refs: list[str] = Field(default_factory=list)
    dynamics_notes_ref: uuid.UUID | None = None


class RitualCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    frequency: str = Field(min_length=1, max_length=120)
    last_occurred: datetime | None = None
    next_expected_at: datetime | None = None


class ResponsibilityCreate(BaseModel):
    member_id: uuid.UUID
    responsibility: str = Field(min_length=1)
    due_at: datetime | None = None
    privacy_domain: str = Field(default="general", min_length=1, max_length=160)


class LoadSignalCreate(BaseModel):
    owner_id: uuid.UUID
    signal_type: str = Field(min_length=1, max_length=120)
    value: float = Field(ge=0, le=1)
    confidence: float = Field(default=1.0, ge=0, le=1)
    source_type: str = Field(min_length=1, max_length=40)
    privacy_domain: str = Field(default="general", min_length=1, max_length=160)
    source_ref: str | None = Field(default=None, max_length=255)
    expires_at: datetime | None = None


@router.get("/state")
async def get_family_state(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    payload = await family_state_for_actor(db, actor)
    await db.commit()
    return payload


@router.get("/relationships")
async def list_relationships(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = list(
        (
            await db.scalars(
                select(Relationship)
                .where(Relationship.family_id == actor.family_id)
                .order_by(Relationship.created_at.asc())
            )
        ).all()
    )
    return [
        {
            "id": str(row.id),
            "member_a_id": str(row.member_a_id),
            "member_b_id": str(row.member_b_id),
            "relationship_type": row.relationship_type,
            "status": row.status,
            "source_type": row.source_type,
            "confidence": row.confidence,
            # Evidence and private-memory references are intentionally not expanded here.
            "has_dynamics_memory": row.dynamics_notes_ref is not None,
        }
        for row in rows
    ]


@router.post("/relationships")
async def create_relationship(
    body: RelationshipCreate, db: DbSession, actor_header: ActorHeader = None
):
    actor = await resolve_actor(db, actor_header)
    ensure_signal_source(body.source_type)
    member_a_id, member_b_id = await ensure_relationship_write_allowed(
        db, actor, body.member_a_id, body.member_b_id
    )
    await ensure_dynamics_memory_ref(db, actor, body.dynamics_notes_ref)
    existing = await get_relationship(
        db,
        family_id=actor.family_id,
        member_a_id=member_a_id,
        member_b_id=member_b_id,
        relationship_type=body.relationship_type,
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Relationship already exists")
    row = Relationship(
        family_id=actor.family_id,
        member_a_id=member_a_id,
        member_b_id=member_b_id,
        relationship_type=body.relationship_type,
        status=body.status,
        source_type=body.source_type,
        confidence=body.confidence,
        evidence_refs_json=body.evidence_refs,
        dynamics_notes_ref=body.dynamics_notes_ref,
    )
    db.add(row)
    await db.commit()
    return {"id": str(row.id), "relationship_type": row.relationship_type}


@router.get("/rituals")
async def list_rituals(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = list(
        (
            await db.scalars(
                select(FamilyRitual)
                .where(FamilyRitual.family_id == actor.family_id, FamilyRitual.active.is_(True))
                .order_by(FamilyRitual.created_at.asc())
            )
        ).all()
    )
    return [
        {
            "id": str(row.id),
            "title": row.title,
            "description": row.description,
            "frequency": row.frequency,
            "last_occurred": row.last_occurred,
            "next_expected_at": row.next_expected_at,
        }
        for row in rows
    ]


@router.post("/rituals")
async def create_ritual(body: RitualCreate, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    if actor.role is Role.GUEST:
        raise HTTPException(status_code=403, detail="Guest cannot create family rituals")
    row = FamilyRitual(
        family_id=actor.family_id,
        owner_id=actor.id,
        title=body.title,
        description=body.description,
        frequency=body.frequency,
        last_occurred=body.last_occurred,
        next_expected_at=body.next_expected_at,
    )
    db.add(row)
    await db.commit()
    return {"id": str(row.id), "title": row.title}


@router.post("/responsibilities")
async def create_responsibility(
    body: ResponsibilityCreate, db: DbSession, actor_header: ActorHeader = None
):
    actor = await resolve_actor(db, actor_header)
    target = await member_in_family(db, actor.family_id, body.member_id)
    allowed = actor.id == target.id or (
        actor.role is Role.OWNER and target.role in {Role.CHILD, Role.TEEN}
    )
    if not allowed:
        raise HTTPException(status_code=403, detail="Cannot assign responsibility to this member")
    row = ResponsibilityAssignment(
        family_id=actor.family_id,
        member_id=target.id,
        created_by=actor.id,
        responsibility=body.responsibility,
        due_at=body.due_at,
        privacy_domain=body.privacy_domain,
    )
    db.add(row)
    await db.commit()
    return {"id": str(row.id), "member_id": str(row.member_id), "status": row.status}


@router.post("/load")
async def create_load_signal(
    body: LoadSignalCreate, db: DbSession, actor_header: ActorHeader = None
):
    actor = await resolve_actor(db, actor_header)
    ensure_signal_source(body.source_type)
    await ensure_signal_write_allowed(db, actor, body.owner_id)
    row = FamilyLoadSignal(
        family_id=actor.family_id,
        owner_id=body.owner_id,
        signal_type=body.signal_type,
        value=body.value,
        confidence=body.confidence,
        source_type=body.source_type,
        privacy_domain=body.privacy_domain,
        source_ref=body.source_ref,
        expires_at=body.expires_at,
    )
    db.add(row)
    await db.commit()
    return signal_payload(row)


@router.get("/load")
async def list_load_signals(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = list(
        (
            await db.scalars(
                select(FamilyLoadSignal)
                .where(FamilyLoadSignal.family_id == actor.family_id)
                .order_by(FamilyLoadSignal.detected_at.desc())
            )
        ).all()
    )
    visible = []
    for row in rows:
        if await may_read(db, actor.id, row.owner_id, row.privacy_domain):
            visible.append(signal_payload(row))
    return visible
