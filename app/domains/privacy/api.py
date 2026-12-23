import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.session import get_db
from app.domains.identity.models import PrivacyDomain
from app.domains.identity.service import ActorHeader, resolve_actor

from .classification import PrivacyStage, classify_pipeline
from .policy_engine import may_read

router = APIRouter(prefix="/privacy", tags=["privacy"])
Db = Annotated[AsyncSession, Depends(get_db)]


class ClassifyRequest(BaseModel):
    explicit_grants: list[PrivacyStage] = []


@router.post("/classify")
async def classify(body: ClassifyRequest, db: Db, actor_id: ActorHeader = None):
    await resolve_actor(db, actor_id)
    return [{"stage": d.stage.value, "allowed": d.allowed, "reason": d.reason} for d in classify_pipeline(set(body.explicit_grants))]


@router.get("/domains/{member_id}")
async def domains(member_id: uuid.UUID, db: Db, actor_id: ActorHeader = None):
    actor = await resolve_actor(db, actor_id)
    rows = (await db.scalars(select(PrivacyDomain).where(PrivacyDomain.member_id == member_id))).all()
    visible = []
    for row in rows:
        if await may_read(db, actor.id, member_id, row.domain_key):
            visible.append({"domain_key": row.domain_key, "visibility_level": row.visibility_level.value})
    if member_id != actor.id and not visible:
        raise HTTPException(status_code=403, detail="Privacy firewall denied access")
    return visible
