import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.identity.models import Role

from .audit import append_audit
from .emergency_stop import active_stop
from .models import GovernanceDecision, GovernanceEffect, RiskAssessment
from .policy_engine import decide
from .risk_engine import assess


async def evaluate(db: AsyncSession, *, actor_id: uuid.UUID, role: Role, action_ref: str, action_type: str, risk_category: str | None, reversible: bool, has_permission: bool, has_consent: bool | None, correlation_id: uuid.UUID) -> GovernanceDecision:
    stop = await active_stop(db)
    vector = assess(action_type, risk_category, reversible)
    risk = RiskAssessment(action_ref=action_ref, risk_category=vector.category.value, risk_level=vector.level.value, blast_radius=vector.blast_radius, reversibility=vector.reversibility)
    db.add(risk); await db.flush()
    if stop:
        effect, refs, rationale = GovernanceEffect.DENY, ["core-immutable:emergency-stop"], "emergency stop is active"
    else:
        effect, refs, rationale = decide(role, action_type, vector.level, has_permission, has_consent)
    decision = GovernanceDecision(action_ref=action_ref, decision=effect, policy_refs=refs, risk_ref=risk.id, actor_id=actor_id, rationale=rationale)
    db.add(decision); await db.flush()
    await append_audit(db, correlation_id, str(actor_id), "governance.decision", {"action_ref": action_ref, "decision": effect.value, "risk_level": vector.level.value, "policy_refs": refs})
    return decision
