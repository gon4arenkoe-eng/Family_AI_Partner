import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.session import get_db
from app.domains.identity.models import Member
from app.domains.identity.service import ActorHeader, resolve_actor

from .governance_hook import authorize_memory_write
from .lineage import get_lineage
from .models import (
    ContradictionResolution,
    EpistemicStatus,
    MemoryContradiction,
    MemoryObject,
    MemoryType,
)
from .retrieval import MemoryBudget, MemoryRetriever
from .storage import MemoryStore

router = APIRouter(prefix="/memory", tags=["memory"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


class ProvenanceInput(BaseModel):
    source: str
    timestamp: datetime
    confidence: float = Field(ge=0, le=1)
    owner: uuid.UUID
    scope: str


class MemoryWrite(BaseModel):
    owner_id: uuid.UUID
    memory_type: MemoryType
    content: dict
    epistemic_status: EpistemicStatus = EpistemicStatus.UNKNOWN
    confidence: float = Field(default=0.0, ge=0, le=1)
    importance: float = Field(default=0.5, ge=0, le=1)
    source: str
    provenance: ProvenanceInput
    privacy_domain: str
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    derived_from_ids: list[uuid.UUID] = Field(default_factory=list)
    transformation_type: str | None = None
    is_sensitive: bool = False


class ContradictionResolve(BaseModel):
    resolution: ContradictionResolution


@router.post("")
async def write_memory(
    body: MemoryWrite,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    owner = await db.scalar(select(Member).where(Member.id == body.owner_id))
    if owner is None or owner.family_id != actor.family_id:
        raise HTTPException(status_code=404, detail="Memory owner not found")

    if body.provenance.owner != body.owner_id:
        raise HTTPException(status_code=422, detail="Provenance owner mismatch")
    if body.provenance.source != body.source:
        raise HTTPException(status_code=422, detail="Provenance source mismatch")
    if abs(body.provenance.confidence - body.confidence) > 1e-9:
        raise HTTPException(status_code=422, detail="Provenance confidence mismatch")
    if body.provenance.scope != body.privacy_domain:
        raise HTTPException(status_code=422, detail="Provenance scope mismatch")

    allowed = await authorize_memory_write(
        db,
        actor_id=actor.id,
        owner_id=body.owner_id,
        memory_type=body.memory_type.value,
        privacy_domain=body.privacy_domain,
    )
    if not allowed:
        raise HTTPException(status_code=403, detail="Memory write not authorized")

    stored = await MemoryStore().write(
        db,
        owner_id=body.owner_id,
        memory_type=body.memory_type,
        content=body.content,
        epistemic_status=body.epistemic_status,
        confidence=body.confidence,
        importance=body.importance,
        source=body.source,
        provenance=body.provenance.model_dump(mode="json"),
        privacy_domain=body.privacy_domain,
        valid_from=body.valid_from,
        valid_until=body.valid_until,
        derived_from_ids=body.derived_from_ids,
        transformation_type=body.transformation_type,
        is_sensitive=body.is_sensitive,
    )

    return {
        "id": str(stored.memory.id),
        "epistemic_status": stored.memory.epistemic_status.value,
        "contradiction_ids": [str(x) for x in stored.contradiction_ids],
        "conflict_detected": bool(stored.contradiction_ids),
    }


@router.get("/search")
async def search_memory(
    db: DbSession,
    actor_header: ActorHeader = None,
    q: str = Query(default=""),
    owner_id: uuid.UUID | None = None,
    memory_type: MemoryType | None = None,
    privacy_domain: str | None = None,
    max_items: int = Query(default=8, ge=1, le=50),
    max_chars: int = Query(default=8000, ge=100, le=100000),
):
    actor = await resolve_actor(db, actor_header)
    items = await MemoryRetriever().search(
        db,
        actor=actor,
        query=q,
        owner_id=owner_id,
        memory_type=memory_type,
        privacy_domain=privacy_domain,
        valid_at=datetime.now(timezone.utc),
        budget=MemoryBudget(max_items=max_items, max_chars=max_chars),
    )
    return {
        "items": [
            {
                "id": str(item.id),
                "owner_id": str(item.owner_id),
                "memory_type": item.memory_type.value,
                "content": item.content,
                "epistemic_status": item.epistemic_status.value,
                "confidence": item.confidence,
                "importance": item.importance,
                "privacy_domain": item.privacy_domain,
            }
            for item in items
        ],
        "budget": {"max_items": max_items, "max_chars": max_chars},
    }


@router.get("/{memory_id}/lineage")
async def lineage(
    memory_id: uuid.UUID,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    memory = await db.scalar(
        select(MemoryObject).where(MemoryObject.id == memory_id)
    )
    if memory is None:
        raise HTTPException(status_code=404, detail="Memory not found")

    visible = await MemoryRetriever().search(
        db,
        actor=actor,
        query="",
        owner_id=memory.owner_id,
        budget=MemoryBudget(max_items=100, max_chars=100000),
    )
    if memory.id not in {item.id for item in visible}:
        raise HTTPException(status_code=404, detail="Memory not found")

    rows = await get_lineage(db, memory_id)
    return {
        "memory_id": str(memory_id),
        "lineage": [
            {
                "derived_from_ids": [str(x) for x in row.derived_from_ids],
                "transformation_type": row.transformation_type,
            }
            for row in rows
        ],
    }


@router.post("/contradictions/{contradiction_id}/resolve")
async def resolve_contradiction(
    contradiction_id: uuid.UUID,
    body: ContradictionResolve,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    contradiction = await db.scalar(
        select(MemoryContradiction).where(
            MemoryContradiction.id == contradiction_id
        )
    )
    if contradiction is None:
        raise HTTPException(status_code=404, detail="Contradiction not found")

    a = await db.scalar(
        select(MemoryObject).where(
            MemoryObject.id == contradiction.object_a_id
        )
    )
    if a is None or a.owner_id != actor.id:
        raise HTTPException(status_code=403, detail="Only memory owner may resolve")

    contradiction.resolution = body.resolution
    contradiction.resolved_at = datetime.now(timezone.utc)
    await db.commit()
    return {"status": "resolved", "resolution": body.resolution.value}
