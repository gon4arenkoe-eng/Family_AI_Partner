import hashlib
import hmac
import json
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import get_settings
from app.core.db.session import get_db
from app.core.security.internal_api import require_internal_api_key
from app.domains.identity.service import ActorHeader, resolve_actor

from .boundary import touches_immutable_core
from .deployment_manager import can_promote, rollout_fraction
from .models import CanaryDeployment, ChangeCandidate, RollbackLog, ValidationRun
from .validator import REQUIRED_DIMENSIONS, validate_candidate

DbSession = Annotated[AsyncSession, Depends(get_db)]

router = APIRouter(tags=["validation"])


class CandidateCreate(BaseModel):
    creator_component: str = Field(min_length=2, max_length=160)
    change_type: str = Field(min_length=2, max_length=80)
    target: str = Field(min_length=2, max_length=255)
    baseline_ref: str = Field(min_length=1, max_length=255)
    candidate_ref: str = Field(min_length=1, max_length=255)
    payload: dict = Field(default_factory=dict)
    risk_score: float = Field(ge=0, le=1)
    reversible: bool = True


class ValidateRequest(BaseModel):
    validator_component: str = Field(min_length=2, max_length=160)
    validator_kind: str = "deterministic"
    baseline_metrics: dict[str, float | bool]
    candidate_metrics: dict[str, float | bool]


class DeployRequest(BaseModel):
    mode: str = Field(pattern="^(shadow|canary|parallel|production)$")
    incident_count: int = Field(default=0, ge=0)
    metrics: dict = Field(default_factory=dict)


class RollbackRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


async def _owned(db: DbSession, candidate_id: uuid.UUID, owner_id: uuid.UUID) -> ChangeCandidate:
    row = await db.scalar(select(ChangeCandidate).where(ChangeCandidate.id == candidate_id, ChangeCandidate.owner_id == owner_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return row


@router.post("/validation/candidates")
async def create_candidate(body: CandidateCreate, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    immutable = touches_immutable_core(body.target, body.payload)
    row = ChangeCandidate(
        owner_id=actor.id,
        creator_component=body.creator_component,
        change_type=body.change_type,
        target=body.target,
        baseline_ref=body.baseline_ref,
        candidate_ref=body.candidate_ref,
        payload_json=body.payload,
        risk_score=body.risk_score,
        reversible=body.reversible,
        touches_immutable_core=immutable,
        status="candidate",
    )
    db.add(row)
    await db.commit()
    return {"id": str(row.id), "status": row.status, "touches_immutable_core": immutable}


@router.get("/validation/candidates")
async def list_candidates(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = (await db.scalars(select(ChangeCandidate).where(ChangeCandidate.owner_id == actor.id))).all()
    return [{"id": str(r.id), "target": r.target, "status": r.status, "creator_component": r.creator_component} for r in rows]


@router.post("/validation/candidates/{candidate_id}/validate")
async def validate_change(
    candidate_id: uuid.UUID,
    body: ValidateRequest,
    db: DbSession,
    actor_header: ActorHeader = None,
    validator_signature: Annotated[str | None, Header(alias="X-Validator-Signature")] = None,
):
    actor = await resolve_actor(db, actor_header)
    row = await _owned(db, candidate_id, actor.id)
    settings = get_settings()
    if settings.app_env.lower() != "local":
        if len(settings.validator_signing_secret) < 32:
            raise HTTPException(status_code=503, detail="Independent validator authentication is not configured")
        signed_data = json.dumps(
            {
                "candidate_id": str(candidate_id),
                "validator_component": body.validator_component,
                "validator_kind": body.validator_kind,
                "baseline_metrics": body.baseline_metrics,
                "candidate_metrics": body.candidate_metrics,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        expected = hmac.new(
            settings.validator_signing_secret.encode("utf-8"), signed_data, hashlib.sha256
        ).hexdigest()
        if not validator_signature or not hmac.compare_digest(validator_signature, expected):
            raise HTTPException(status_code=401, detail="Valid independent validator signature required")
    if body.validator_component.strip().lower() == row.creator_component.strip().lower():
        raise HTTPException(status_code=409, detail="Creator component cannot validate its own candidate")
    row.status = "validating"
    outcome = validate_candidate(
        body.baseline_metrics,
        body.candidate_metrics,
        creator_component=row.creator_component,
        validator_component=body.validator_component,
        immutable_core=row.touches_immutable_core,
    )
    run = ValidationRun(
        candidate_id=row.id,
        validator_component=body.validator_component,
        validator_kind=body.validator_kind,
        baseline_metrics_json=body.baseline_metrics,
        candidate_metrics_json=body.candidate_metrics,
        dimensions_json=outcome.dimensions,
        reasons_json=outcome.reasons,
        aggregate_score=outcome.aggregate_score,
        regression_detected=outcome.regression_detected,
        status="passed" if outcome.passed else "failed",
    )
    db.add(run)
    row.status = "approved" if outcome.passed else "rejected"
    await db.commit()
    return {
        "candidate_id": str(row.id),
        "validation_run_id": str(run.id),
        "status": row.status,
        "passed": outcome.passed,
        "regression_detected": outcome.regression_detected,
        "aggregate_score": outcome.aggregate_score,
        "dimensions": outcome.dimensions,
        "reasons": outcome.reasons,
        "required_dimensions": list(REQUIRED_DIMENSIONS),
    }


@router.get("/validation/candidates/{candidate_id}/runs")
async def validation_runs(candidate_id: uuid.UUID, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    await _owned(db, candidate_id, actor.id)
    rows = (await db.scalars(select(ValidationRun).where(ValidationRun.candidate_id == candidate_id))).all()
    return [{"id": str(r.id), "validator_component": r.validator_component, "status": r.status, "dimensions": r.dimensions_json} for r in rows]


@router.post("/validation/candidates/{candidate_id}/deploy")
async def deploy_candidate(
    candidate_id: uuid.UUID,
    body: DeployRequest,
    db: DbSession,
    actor_header: ActorHeader = None,
    _internal_auth: None = Depends(require_internal_api_key),
):
    actor = await resolve_actor(db, actor_header)
    row = await _owned(db, candidate_id, actor.id)
    last_run = await db.scalar(
        select(ValidationRun).where(ValidationRun.candidate_id == row.id).order_by(ValidationRun.created_at.desc())
    )
    validation_passed = last_run is not None and last_run.status == "passed"
    if not can_promote(row.status, body.mode, incident_count=body.incident_count, validation_passed=validation_passed):
        raise HTTPException(status_code=409, detail=f"Promotion blocked: {row.status} -> {body.mode}")
    deployment = CanaryDeployment(
        candidate_id=row.id,
        mode=body.mode,
        traffic_fraction=rollout_fraction(body.mode),
        incident_count=body.incident_count,
        metrics_json=body.metrics,
        status="completed" if body.incident_count == 0 else "failed",
    )
    db.add(deployment)
    row.status = body.mode
    await db.commit()
    return {"candidate_id": str(row.id), "mode": body.mode, "status": row.status, "traffic_fraction": deployment.traffic_fraction}


@router.post("/validation/candidates/{candidate_id}/rollback")
async def rollback_candidate(candidate_id: uuid.UUID, body: RollbackRequest, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    row = await _owned(db, candidate_id, actor.id)
    if row.status not in {"shadow", "canary", "parallel", "production"}:
        raise HTTPException(status_code=409, detail="Candidate is not deployed")
    if not row.reversible:
        raise HTTPException(status_code=409, detail="Candidate is not reversible")
    previous = row.status
    row.status = "rolled_back"
    log = RollbackLog(candidate_id=row.id, actor_id=actor.id, from_status=previous, reason=body.reason, restored_ref=row.baseline_ref)
    db.add(log)
    await db.commit()
    return {"candidate_id": str(row.id), "status": row.status, "restored_ref": row.baseline_ref}


