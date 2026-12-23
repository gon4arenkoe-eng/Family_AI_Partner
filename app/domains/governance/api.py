import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.session import get_db
from app.domains.identity.models import Member
from app.domains.identity.service import ActorHeader, require_owner, resolve_actor
from app.domains.privacy.policy_engine import may_read

from .authorization import has_permission
from .consent import revoke
from .emergency_stop import active_stop, release, trigger
from .models import Consent, GovernanceEffect, GovernancePolicy
from .service import evaluate

router = APIRouter(tags=["governance"])
Db = Annotated[AsyncSession, Depends(get_db)]


class ConsentGrant(BaseModel):
    granted_to: uuid.UUID
    scope: str
    expires_at: datetime | None = None
    revocable: bool = True
    one_time: bool = False


@router.post("/consent")
async def grant_consent(body: ConsentGrant, db: Db, actor_id: ActorHeader = None):
    actor = await resolve_actor(db, actor_id)
    target = await db.get(Member, body.granted_to)
    if target is None or target.family_id != actor.family_id:
        raise HTTPException(status_code=400, detail="Consent target must be a family member")
    row = Consent(subject_member_id=actor.id, granted_to=body.granted_to, scope=body.scope, expires_at=body.expires_at, revocable=body.revocable, one_time=body.one_time)
    db.add(row); await db.commit(); await db.refresh(row)
    return {"id": str(row.id), "scope": row.scope}


@router.delete("/consent/{consent_id}")
async def revoke_consent(consent_id: uuid.UUID, db: Db, actor_id: ActorHeader = None):
    actor = await resolve_actor(db, actor_id)
    row = await db.get(Consent, consent_id)
    if row is None or row.subject_member_id != actor.id:
        raise HTTPException(status_code=404, detail="Consent not found")
    await revoke(db, row); await db.commit(); return {"revoked": True}


@router.get("/consent")
async def list_consent(db: Db, actor_id: ActorHeader = None):
    actor = await resolve_actor(db, actor_id)
    rows = (await db.scalars(select(Consent).where(Consent.subject_member_id == actor.id))).all()
    return [{"id": str(r.id), "granted_to": str(r.granted_to), "scope": r.scope, "revoked": r.revoked_at is not None} for r in rows]


class PolicyCreate(BaseModel):
    name: str
    priority: int = 100
    condition_json: dict = {}
    effect: str


@router.post("/governance/policies")
async def create_policy(body: PolicyCreate, db: Db, actor_id: ActorHeader = None):
    actor = await resolve_actor(db, actor_id); require_owner(actor)
    existing = await db.scalar(select(GovernancePolicy).where(GovernancePolicy.name == body.name).order_by(GovernancePolicy.version.desc()))
    version = 1 if existing is None else existing.version + 1
    row = GovernancePolicy(name=body.name, priority=body.priority, condition_json=body.condition_json, effect=GovernanceEffect(body.effect), version=version)
    db.add(row); await db.commit(); await db.refresh(row)
    return {"id": str(row.id), "version": row.version}


class EvaluateRequest(BaseModel):
    action_ref: str
    action_type: str
    capability: str
    scope: str
    risk_category: str | None = None
    reversible: bool = True
    data_owner_id: uuid.UUID | None = None
    privacy_domain: str | None = None


@router.post("/governance/evaluate")
async def governance_evaluate(body: EvaluateRequest, request: Request, db: Db, actor_id: ActorHeader = None):
    actor = await resolve_actor(db, actor_id)
    permission = await has_permission(db, actor.id, body.capability, body.scope)
    consent_ok: bool | None = None
    if body.data_owner_id is not None:
        if not body.privacy_domain:
            raise HTTPException(status_code=400, detail="privacy_domain required for data action")
        consent_ok = await may_read(db, actor.id, body.data_owner_id, body.privacy_domain)
    decision = await evaluate(db, actor_id=actor.id, role=actor.role, action_ref=body.action_ref, action_type=body.action_type, risk_category=body.risk_category, reversible=body.reversible, has_permission=permission, has_consent=consent_ok, correlation_id=uuid.UUID(request.state.correlation_id))
    await db.commit()
    risk = await db.get(__import__('app.domains.governance.models', fromlist=['RiskAssessment']).RiskAssessment, decision.risk_ref)
    return {"decision_id": str(decision.id), "decision": decision.decision.value, "risk_level": risk.risk_level, "risk_category": risk.risk_category, "policy_refs": decision.policy_refs, "rationale": decision.rationale}


@router.post("/emergency-stop")
async def emergency_trigger(db: Db, actor_id: ActorHeader = None):
    actor = await resolve_actor(db, actor_id)
    try: row = await trigger(db, actor.id, actor.role, "all")
    except PermissionError as exc: raise HTTPException(status_code=403, detail=str(exc)) from exc
    await db.commit(); return {"active": True, "id": str(row.id)}


@router.get("/emergency-stop")
async def emergency_status(db: Db, actor_id: ActorHeader = None):
    await resolve_actor(db, actor_id)
    row = await active_stop(db); return {"active": row is not None}


@router.delete("/emergency-stop")
async def emergency_release(db: Db, actor_id: ActorHeader = None):
    actor = await resolve_actor(db, actor_id); row = await active_stop(db)
    if row is None: return {"active": False}
    try: await release(db, row, actor.role)
    except PermissionError as exc: raise HTTPException(status_code=403, detail=str(exc)) from exc
    await db.commit(); return {"active": False}
