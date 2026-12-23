import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.identity.models import Member, Role
from app.domains.identity.service import Actor
from app.domains.memory.models import MemoryObject

from .engine import ALLOWED_SIGNAL_SOURCES, normalized_pair
from .models import FamilyLoadSignal, Relationship


async def member_in_family(db: AsyncSession, family_id: uuid.UUID, member_id: uuid.UUID) -> Member:
    member = await db.scalar(select(Member).where(Member.id == member_id))
    if member is None or member.family_id != family_id:
        raise HTTPException(status_code=404, detail="Family member not found")
    return member


async def ensure_relationship_write_allowed(
    db: AsyncSession, actor: Actor, member_a_id: uuid.UUID, member_b_id: uuid.UUID
) -> tuple[uuid.UUID, uuid.UUID]:
    await member_in_family(db, actor.family_id, member_a_id)
    await member_in_family(db, actor.family_id, member_b_id)
    if actor.id not in {member_a_id, member_b_id}:
        raise HTTPException(
            status_code=403,
            detail="Relationship changes require participation by the acting member",
        )
    return normalized_pair(member_a_id, member_b_id)


async def ensure_dynamics_memory_ref(
    db: AsyncSession, actor: Actor, memory_id: uuid.UUID | None
) -> None:
    if memory_id is None:
        return
    memory = await db.scalar(select(MemoryObject).where(MemoryObject.id == memory_id))
    if memory is None:
        raise HTTPException(status_code=404, detail="Relationship memory reference not found")
    if memory.owner_id != actor.id:
        raise HTTPException(
            status_code=403,
            detail="Only the owner may attach a private memory reference to a relationship",
        )


def ensure_signal_source(source_type: str) -> None:
    if source_type not in ALLOWED_SIGNAL_SOURCES:
        raise HTTPException(
            status_code=422,
            detail="Signal source must be explicit, observable or historical_pattern",
        )


async def ensure_signal_write_allowed(
    db: AsyncSession, actor: Actor, owner_id: uuid.UUID
) -> Member:
    member = await member_in_family(db, actor.family_id, owner_id)
    if actor.id == owner_id:
        return member
    if actor.role is Role.OWNER and member.role in {Role.CHILD, Role.TEEN}:
        return member
    raise HTTPException(status_code=403, detail="Cannot record another adult's personal signal")


async def get_relationship(
    db: AsyncSession,
    *,
    family_id: uuid.UUID,
    member_a_id: uuid.UUID,
    member_b_id: uuid.UUID,
    relationship_type: str,
) -> Relationship | None:
    a, b = normalized_pair(member_a_id, member_b_id)
    return await db.scalar(
        select(Relationship).where(
            Relationship.family_id == family_id,
            Relationship.member_a_id == a,
            Relationship.member_b_id == b,
            Relationship.relationship_type == relationship_type,
        )
    )


def signal_payload(signal: FamilyLoadSignal) -> dict:
    return {
        "id": str(signal.id),
        "owner_id": str(signal.owner_id),
        "signal_type": signal.signal_type,
        "value": signal.value,
        "confidence": signal.confidence,
        "source_type": signal.source_type,
        "privacy_domain": signal.privacy_domain,
        "source_ref": signal.source_ref,
        "detected_at": signal.detected_at,
        "expires_at": signal.expires_at,
    }
