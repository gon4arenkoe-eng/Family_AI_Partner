import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.governance.authorization import has_permission
from app.domains.governance.models import GovernanceEffect, RiskAssessment
from app.domains.governance.service import evaluate
from app.domains.identity.models import Member
from app.domains.perception.device_commands import (
    SUPPORTED_DEVICE_CONTROL_CAPABILITIES,
    DeviceCommandError,
    execute_device_command,
    validate_device_command,
)

from .adapters import SyntheticSafeAdapter
from .budget import BudgetExceededError, consume_budget
from .models import ActionEffect, ActionQuarantine, ActionRecord, Tool
from .policy import autonomous_capability_allowed, category_allowed
from .quarantine import should_quarantine


class ActionBlockedError(PermissionError):
    pass


async def authorize_action(
    db: AsyncSession,
    *,
    action: ActionRecord,
    actor: Member,
) -> tuple[str, uuid.UUID, uuid.UUID]:
    if not category_allowed(action.category):
        action.status = "blocked"
        raise ActionBlockedError(f"Action category '{action.category}' is explicitly denied.")
    is_device_command = action.capability in SUPPORTED_DEVICE_CONTROL_CAPABILITIES
    if not autonomous_capability_allowed(action.capability) and not is_device_command:
        action.status = "blocked"
        raise ActionBlockedError(f"Capability '{action.capability}' is not enabled for Phase 6 autonomy.")

    if is_device_command:
        try:
            await validate_device_command(
                db,
                actor=actor,
                capability=action.capability,
                payload=action.payload_json,
            )
        except DeviceCommandError as exc:
            action.status = "blocked"
            raise ActionBlockedError(str(exc)) from exc

    tool = await db.get(Tool, action.tool_id)
    if tool is None:
        raise LookupError("Registered tool not found.")

    # Tool authorization scope is distinct from the action domain used for
    # budgeting/routing. Phase 6 registered tools are granted under the
    # dedicated gate6 permission scope; action.domain remains a budget bucket.
    permission = await has_permission(db, actor.id, tool.required_permission, "gate6")
    decision = await evaluate(
        db,
        actor_id=actor.id,
        role=actor.role,
        action_ref=str(action.id),
        action_type="read_action" if action.capability == "research.search" else "safe_action",
        risk_category=tool.risk_category,
        reversible=tool.reversible,
        has_permission=permission,
        has_consent=None,
        correlation_id=uuid.uuid4(),
    )
    risk = await db.get(RiskAssessment, decision.risk_ref)
    action.risk_assessment_ref = decision.risk_ref
    action.governance_decision_ref = decision.id

    if decision.decision == GovernanceEffect.DENY:
        action.status = "blocked"
        raise ActionBlockedError(decision.rationale)
    if decision.decision == GovernanceEffect.REQUIRE_CONFIRMATION:
        action.confirmation_required = True
    if is_device_command:
        # Physical device commands are always explicitly confirmed, including
        # actions that a future risk-policy change would otherwise allow.
        action.confirmation_required = True

    action.status = "authorized"
    return decision.decision.value, decision.id, risk.id


async def execute_action(
    db: AsyncSession,
    *,
    action: ActionRecord,
    actor: Member,
    confirmed: bool,
) -> ActionRecord:
    if action.status == "completed":
        return action

    await authorize_action(db, action=action, actor=actor)

    if action.confirmation_required and not confirmed:
        raise ActionBlockedError("Human confirmation required by Governance.")

    # A human confirmation does not exempt a device action from action budgets.
    # Explicit actions still pass all Phase 6 control limits.
    try:
        await consume_budget(
            db,
            member_id=actor.id,
            domain=action.domain,
            # This bucket is selected only after authorize_action and after
            # an independent, consumed confirmation token has been verified.
            confirmed_device=(
                action.capability in SUPPORTED_DEVICE_CONTROL_CAPABILITIES
                and action.confirmation_required
                and confirmed
            ),
        )
    except BudgetExceededError:
        action.status = "blocked"
        raise

    action.started_at = datetime.now(timezone.utc)
    action.heartbeat_at = action.started_at
    action.status = "executing"

    existing_effect = await db.scalar(
        select(ActionEffect).where(ActionEffect.action_id == action.id)
    )
    if existing_effect is None:
        tool = await db.get(Tool, action.tool_id)
        if action.capability in SUPPORTED_DEVICE_CONTROL_CAPABILITIES:
            try:
                result = await execute_device_command(
                    db,
                    actor=actor,
                    capability=action.capability,
                    payload=action.payload_json,
                    action_id=str(action.id),
                )
            except DeviceCommandError as exc:
                result = {
                    "operation": action.capability,
                    "technical_success": False,
                    "verified": False,
                    "error": str(exc),
                }
        else:
            result = SyntheticSafeAdapter().execute(
                tool_name=tool.name,
                capability=action.capability,
                payload=action.payload_json,
            )
        db.add(ActionEffect(action_id=action.id, effect_json=result))
    else:
        result = existing_effect.effect_json

    action.status = "verifying"
    expected = {"operation": action.capability}
    if should_quarantine(expected=expected, actual=result):
        action.status = "quarantined"
        db.add(ActionQuarantine(action_id=action.id, reason="Outcome verification anomaly."))
    elif result.get("technical_success") and result.get("verified"):
        action.status = "completed"
    else:
        action.status = "failed"

    action.result_json = {
        "execution": "technically_successful" if result.get("technical_success") else "failed",
        "outcome": "verified" if result.get("verified") else "failed",
        "adapter_result": result,
    }
    action.completed_at = datetime.now(timezone.utc)
    await db.flush()
    return action
