import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.session import get_db
from app.domains.governance.confirmation import (
    ConfirmationError,
    consume_action_confirmation,
    issue_action_confirmation,
)
from app.domains.identity.service import ActorHeader, require_owner, resolve_actor
from app.domains.perception.device_commands import (
    HOME_ASSISTANT_CONTROL_CAPABILITIES,
    SUPPORTED_DEVICE_CONTROL_CAPABILITIES,
    validate_device_command_input,
)
from app.domains.perception.models import Device, DeviceCapability

from .action_pipeline import ActionBlockedError, execute_action
from .budget import BudgetExceededError
from .dry_run import build_dry_run
from .models import ActionEffect, ActionPlan, ActionRecord, Tool
from .policy import category_allowed
from .research.web_search import WebSearchProvider
from .simulation import simulate

router = APIRouter(tags=["actions"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


class PlanCreate(BaseModel):
    tool_name: str
    payload: dict = Field(default_factory=dict)
    domain: str = Field(default="general", min_length=1, max_length=120)
    idempotency_key: str = Field(min_length=1, max_length=255)
    decision_ref: str | None = None


class ExecuteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_token: str | None = Field(default=None, min_length=32, max_length=512)


class ConfirmationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str | None = Field(default=None, min_length=10, max_length=256)


class DeviceCommandPlan(BaseModel):
    device_id: uuid.UUID
    capability: str = Field(min_length=2, max_length=160)
    command: str = Field(min_length=2, max_length=40, pattern=r"^[a-z_]+$")
    parameters: dict = Field(default_factory=dict, max_length=8)
    idempotency_key: str = Field(min_length=1, max_length=255)


class ResearchRequest(BaseModel):
    query: str = Field(min_length=1)


@router.get("/tools")
async def list_tools(
    db: DbSession,
    actor_header: ActorHeader = None,
):
    await resolve_actor(db, actor_header)
    rows = (await db.scalars(select(Tool).order_by(Tool.name))).all()
    return [
        {
            "name": row.name,
            "capability": row.capability,
            "category": row.category,
            "risk_category": row.risk_category,
            "reversible": row.reversible,
            "health": row.health,
            "version": row.version,
        }
        for row in rows
    ]


@router.post("/actions/plan")
async def create_plan(
    body: PlanCreate,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    tool = await db.scalar(select(Tool).where(Tool.name == body.tool_name))
    if tool is None:
        raise HTTPException(status_code=404, detail="Tool not registered")

    existing = await db.scalar(
        select(ActionRecord).where(
            ActionRecord.owner_id == actor.id,
            ActionRecord.idempotency_key == body.idempotency_key,
        )
    )
    if existing is not None:
        return {
            "plan_id": str(existing.plan_id),
            "action_id": str(existing.id),
            "idempotent_replay": True,
            "status": existing.status,
        }

    plan = ActionPlan(
        owner_id=actor.id,
        decision_ref=body.decision_ref,
        steps_json=[{"tool": tool.name, "depends_on": []}],
        status="planned",
    )
    db.add(plan)
    await db.flush()

    action = ActionRecord(
        owner_id=actor.id,
        plan_id=plan.id,
        tool_id=tool.id,
        domain=body.domain,
        capability=tool.capability,
        category=tool.category,
        payload_json=body.payload,
        preconditions_json={"tool_health": "healthy", "permission_required": tool.required_permission},
        postconditions_json={"expected_operation": tool.capability},
        status="planned",
        idempotency_key=body.idempotency_key,
        result_json={},
    )
    db.add(action)
    await db.commit()
    return {
        "plan_id": str(plan.id),
        "action_id": str(action.id),
        "idempotent_replay": False,
        "status": action.status,
    }


@router.post("/devices/actions/plan", status_code=201)
async def create_device_action_plan(
    body: DeviceCommandPlan,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    """Create a governed Phase 6 action for an explicitly registered device write capability."""
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    if body.capability not in SUPPORTED_DEVICE_CONTROL_CAPABILITIES:
        raise HTTPException(status_code=422, detail="Unsupported device control capability")

    device = await db.scalar(
        select(Device).where(
            Device.id == body.device_id,
            Device.family_id == actor.family_id,
            Device.owner_id == actor.id,
        )
    )
    if device is None:
        raise HTTPException(status_code=404, detail="Owned device not found")
    expected_adapter = (
        "home_assistant"
        if body.capability in HOME_ASSISTANT_CONTROL_CAPABILITIES
        else "computer_agent"
    )
    if device.adapter_name != expected_adapter:
        raise HTTPException(status_code=422, detail="Capability does not match the device adapter")
    capability_row = await db.scalar(
        select(DeviceCapability).where(
            DeviceCapability.device_id == device.id,
            DeviceCapability.capability == body.capability,
            DeviceCapability.read_write.in_(("write", "both")),
        )
    )
    if capability_row is None:
        raise HTTPException(status_code=403, detail="Device does not expose this write capability")
    try:
        validate_device_command_input(
            capability=body.capability,
            command=body.command,
            parameters=body.parameters,
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    existing = await db.scalar(
        select(ActionRecord).where(
            ActionRecord.owner_id == actor.id,
            ActionRecord.idempotency_key == body.idempotency_key,
        )
    )
    if existing is not None:
        return {
            "plan_id": str(existing.plan_id),
            "action_id": str(existing.id),
            "idempotent_replay": True,
            "status": existing.status,
            "confirmation_required": True,
        }

    tool = await db.scalar(
        select(Tool).where(
            Tool.capability == body.capability,
            Tool.category == "device_control",
            Tool.health == "healthy",
        )
    )
    if tool is None:
        raise HTTPException(status_code=409, detail="Device action tool is not registered")
    plan = ActionPlan(
        owner_id=actor.id,
        steps_json=[{"tool": tool.name, "device_id": str(device.id), "command": body.command}],
        status="planned",
    )
    db.add(plan)
    await db.flush()
    action = ActionRecord(
        owner_id=actor.id,
        plan_id=plan.id,
        tool_id=tool.id,
        domain="device",
        capability=body.capability,
        category="device_control",
        payload_json={
            "device_id": str(device.id),
            "command": body.command,
            "parameters": body.parameters,
        },
        preconditions_json={
            "device_trust": "trusted",
            "device_health": "healthy",
            "human_confirmation": True,
        },
        postconditions_json={"expected_operation": body.capability, "verified": True},
        status="planned",
        idempotency_key=body.idempotency_key,
        confirmation_required=True,
        result_json={},
    )
    db.add(action)
    await db.commit()
    return {
        "plan_id": str(plan.id),
        "action_id": str(action.id),
        "idempotent_replay": False,
        "status": action.status,
        "confirmation_required": True,
    }


async def _owned_action(db: AsyncSession, action_id: uuid.UUID, actor_id: uuid.UUID) -> ActionRecord:
    action = await db.get(ActionRecord, action_id)
    if action is None:
        raise HTTPException(status_code=404, detail="Action not found")
    if action.owner_id != actor_id:
        raise HTTPException(status_code=403, detail="Action is private to its owner")
    return action


@router.post("/actions/{action_id}/dry-run")
async def dry_run_action(
    action_id: uuid.UUID,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    action = await _owned_action(db, action_id, actor.id)
    tool = await db.get(Tool, action.tool_id)
    if not category_allowed(action.category):
        raise HTTPException(status_code=403, detail="Action category explicitly denied")
    return {
        "dry_run": build_dry_run(
            tool_name=tool.name,
            capability=action.capability,
            payload=action.payload_json,
        ),
        "simulation": simulate(
            capability=action.capability,
            payload=action.payload_json,
            reversible=tool.reversible,
            risk_category=tool.risk_category,
        ),
    }


@router.post("/actions/{action_id}/confirmation", status_code=201)
async def confirm_action(
    action_id: uuid.UUID,
    body: ConfirmationRequest,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    action = await _owned_action(db, action_id, actor.id)
    try:
        raw_token, confirmation = await issue_action_confirmation(
            db,
            action=action,
            member_id=actor.id,
            password=body.password,
        )
        await db.commit()
    except ConfirmationError as exc:
        await db.commit()
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {
        "action_id": str(action.id),
        "confirmation_token": raw_token,
        "expires_at": confirmation.expires_at.isoformat(),
        "single_use": True,
    }


@router.post("/actions/{action_id}/execute")
async def execute(
    action_id: uuid.UUID,
    body: ExecuteRequest,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    action = await _owned_action(db, action_id, actor.id)
    confirmation_granted = False
    if body.confirmation_token:
        try:
            confirmation_granted = await consume_action_confirmation(
                db,
                action=action,
                member_id=actor.id,
                raw_token=body.confirmation_token,
            )
        except ConfirmationError as exc:
            await db.commit()
            raise HTTPException(status_code=403, detail=str(exc)) from exc
    try:
        action = await execute_action(
            db,
            action=action,
            actor=actor,
            confirmed=confirmation_granted,
        )
        await db.commit()
    except BudgetExceededError as exc:
        await db.commit()
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except ActionBlockedError as exc:
        await db.commit()
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    return {
        "action_id": str(action.id),
        "status": action.status,
        "governance_decision_ref": (
            str(action.governance_decision_ref) if action.governance_decision_ref else None
        ),
        "risk_assessment_ref": (
            str(action.risk_assessment_ref) if action.risk_assessment_ref else None
        ),
        "result": action.result_json,
    }


@router.get("/actions/{action_id}/status")
async def action_status(
    action_id: uuid.UUID,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    action = await _owned_action(db, action_id, actor.id)
    effect_count = await db.scalar(
        select(func.count()).select_from(ActionEffect).where(ActionEffect.action_id == action.id)
    )
    return {
        "action_id": str(action.id),
        "status": action.status,
        "effect_count": effect_count,
        "governance_decision_ref": (
            str(action.governance_decision_ref) if action.governance_decision_ref else None
        ),
        "result": action.result_json,
    }


@router.post("/research/search")
async def research_search(
    body: ResearchRequest,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    await resolve_actor(db, actor_header)
    return {
        "query": body.query,
        "mode": "read_only",
        "results": WebSearchProvider().search(body.query),
    }
