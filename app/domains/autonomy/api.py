from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.security.internal_api import require_internal_api_key

from .autonomy_matrix import AutonomyMatrix
from .autonomy_score import ReliabilityProfile, compute_score
from .blast_radius import BlastRadius
from .controller import AutonomyController

router = APIRouter(prefix="/api/v1/autonomy", tags=["autonomy"], dependencies=[Depends(require_internal_api_key)])
_matrix = AutonomyMatrix()


class CheckRequest(BaseModel):
    domain: str
    action_ref: str
    success_count: int = Field(default=100, ge=0)
    failure_count: int = Field(default=0, ge=0)
    override_count: int = Field(default=0, ge=0)
    critical_failure_count: int = Field(default=0, ge=0)
    risk: float = Field(default=0.10, ge=0, le=1)
    reversibility: float = Field(default=1.0, ge=0, le=1)
    confidence: float = Field(default=0.95, ge=0, le=1)
    objects_affected: int = Field(default=1, ge=0)
    monetary_value: float = Field(default=0.0, ge=0)
    irreversible: bool = False
    external_recipients: int = Field(default=0, ge=0)
    actor_role: str = "adult"
    emergency_active: bool = False
    policy_allows: bool = True
    consent_allows: bool = True
    risk_of_inaction: float = Field(default=0.0, ge=0, le=1)


@router.get("/matrix")
async def get_matrix() -> list[dict]:
    return [
        {
            "domain": entry.domain,
            "current_level": entry.current_level.code,
            "last_changed_at": entry.last_changed_at,
            "changed_reason": entry.changed_reason,
        }
        for entry in _matrix.entries()
    ]


@router.post("/check")
async def check_autonomy(payload: CheckRequest) -> dict:
    score = compute_score(
        ReliabilityProfile(
            success_count=payload.success_count,
            failure_count=payload.failure_count,
            override_count=payload.override_count,
            critical_failure_count=payload.critical_failure_count,
        )
    )
    radius = BlastRadius(
        objects_affected=payload.objects_affected,
        monetary_value=payload.monetary_value,
        irreversible=payload.irreversible,
        external_recipients=payload.external_recipients,
    )
    decision = AutonomyController(_matrix).check(
        domain=payload.domain,
        action_ref=payload.action_ref,
        score=score,
        risk=payload.risk,
        reversibility=payload.reversibility,
        confidence=payload.confidence,
        blast_radius=radius,
        actor_role=payload.actor_role,
        emergency_active=payload.emergency_active,
        policy_allows=payload.policy_allows,
        consent_allows=payload.consent_allows,
        risk_of_inaction=payload.risk_of_inaction,
    )
    data = asdict(decision)
    data["level"] = decision.level.code
    data["effect"] = decision.effect.value
    return data


@router.get("/incidents")
async def incidents_contract() -> dict:
    return {
        "contract": "FAILURE -> INCIDENT -> RECALIBRATION -> AUTONOMY_DOWN",
        "audit_required": True,
    }
