from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.session import get_db

from .models import Family, Member
from .service import ActorHeader, resolve_actor

router = APIRouter(prefix="/identity", tags=["identity"])
Db = Annotated[AsyncSession, Depends(get_db)]


@router.get("/families")
async def families(db: Db, actor_id: ActorHeader = None):
    actor = await resolve_actor(db, actor_id)
    family = await db.get(Family, actor.family_id)
    return [{"id": str(family.id)}]


@router.get("/members")
async def members(db: Db, actor_id: ActorHeader = None):
    actor = await resolve_actor(db, actor_id)
    rows = (await db.scalars(select(Member).where(Member.family_id == actor.family_id))).all()
    return [{"id": str(row.id), "role": row.role.value, "profile": row.profile} for row in rows]
