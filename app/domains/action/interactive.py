"""Explicitly confirmed, DB-backed interactive computer action plans.

Both text UI and native voice use this same route.  An imperative creates a plan,
not an authorization; only a separate confirmation executes it.  Every action
uses the normal Phase 6 governance, budget and verification pipeline.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.governance.confirmation import (
    consume_action_confirmation,
    issue_action_confirmation,
)
from app.domains.identity.models import Member, Role
from app.domains.perception.device_commands import validate_device_command_input
from app.domains.perception.models import Device, DeviceCapability

from .action_pipeline import ActionBlockedError, execute_action
from .models import ActionPlan, ActionRecord, Tool
from .voice_intent import ComputerIntent


PLAN_TTL_SECONDS = 180
MAX_INTERACTIVE_STEPS = 5
PLAN_SOURCE = "interactive_explicit_consent_v2"


class InteractiveActionError(RuntimeError):
    pass


def _fresh(created_at: datetime | None) -> bool:
    if created_at is None:
        return False
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    age = datetime.now(timezone.utc) - created_at
    return timedelta(0) <= age <= timedelta(seconds=PLAN_TTL_SECONDS)


async def _owner_device(db: AsyncSession, actor) -> tuple[Member, Device]:
    if actor.role != Role.OWNER:
        raise InteractiveActionError("Управление компьютером доступно только владельцу.")
    member = await db.get(Member, actor.id)
    if member is None:
        raise InteractiveActionError("Профиль владельца не найден.")
    devices = (await db.scalars(select(Device).where(
        Device.family_id == actor.family_id,
        Device.owner_id == actor.id,
        Device.adapter_name == "computer_agent",
    ))).all()
    ready = [d for d in devices if d.trust_level == "trusted" and d.health_status == "healthy"]
    if len(ready) != 1:
        raise InteractiveActionError(
            "Computer Agent не подключён или не готов к управлению."
            if not ready else "Найдено несколько активных Computer Agent."
        )
    return member, ready[0]


async def propose_interactive_computer_intents(
    db: AsyncSession, *, actor, intents: list[ComputerIntent],
) -> dict:
    """Validate all steps before recording a pending action plan; never execute."""
    if not intents or len(intents) > MAX_INTERACTIVE_STEPS:
        raise InteractiveActionError("План должен содержать от 1 до 5 действий.")
    _member, device = await _owner_device(db, actor)
    resolved: list[tuple[ComputerIntent, Tool]] = []
    for intent in intents:
        if intent.capability not in {"computer.apps.launch", "computer.browser.open"}:
            raise InteractiveActionError("Эта операция не разрешена в голосовом сценарии.")
        capability = await db.scalar(select(DeviceCapability).where(
            DeviceCapability.device_id == device.id,
            DeviceCapability.capability == intent.capability,
            DeviceCapability.read_write.in_(("write", "both")),
        ))
        if capability is None:
            raise InteractiveActionError(f"Устройство не разрешает {intent.capability}.")
        try:
            validate_device_command_input(
                capability=intent.capability, command=intent.command, parameters=intent.parameters,
            )
        except (TypeError, ValueError) as exc:
            raise InteractiveActionError(str(exc)) from exc
        tool = await db.scalar(select(Tool).where(
            Tool.capability == intent.capability,
            Tool.category == "device_control",
            Tool.health == "healthy",
        ))
        if tool is None:
            raise InteractiveActionError(f"Action tool для {intent.capability} не зарегистрирован.")
        resolved.append((intent, tool))

    # Never silently replace an unconfirmed command from another device/channel.
    previous = await pending_interactive_plan(db, actor=actor)
    if previous is not None:
        raise InteractiveActionError(
            "Уже есть неподтверждённая команда. Сначала скажите «Фима, отмена» "
            "или «Фима, подтверждаю»."
        )

    plan = ActionPlan(
        owner_id=actor.id,
        steps_json=[{"tool": tool.name, "device_id": str(device.id),
                     "command": intent.command, "label": intent.label,
                     "source": PLAN_SOURCE} for intent, tool in resolved],
        status="planned",
    )
    db.add(plan)
    await db.flush()
    actions: list[ActionRecord] = []
    for intent, tool in resolved:
        action = ActionRecord(
            owner_id=actor.id, plan_id=plan.id, tool_id=tool.id,
            domain="device", capability=intent.capability, category="device_control",
            payload_json={"device_id": str(device.id), "command": intent.command,
                          "parameters": intent.parameters},
            preconditions_json={"device_trust": "trusted", "device_health": "healthy",
                                "human_confirmation": "pending", "step_index": len(actions)},
            postconditions_json={"expected_operation": intent.capability, "verified": True},
            status="planned", idempotency_key="interactive-" + str(uuid.uuid4()),
            confirmation_required=True, result_json={},
        )
        db.add(action)
        actions.append(action)
    await db.commit()
    return {"plan_id": str(plan.id), "action_ids": [str(a.id) for a in actions],
            "labels": [intent.label for intent in intents], "status": "awaiting_confirmation",
            "expires_in_seconds": PLAN_TTL_SECONDS}


async def pending_interactive_plan(db: AsyncSession, *, actor) -> ActionPlan | None:
    rows = (await db.scalars(select(ActionPlan).where(
        ActionPlan.owner_id == actor.id, ActionPlan.status == "planned",
    ).order_by(ActionPlan.created_at.desc()).limit(12))).all()
    pending = [p for p in rows if p.steps_json and
               all(s.get("source") == PLAN_SOURCE for s in p.steps_json)]
    fresh = [p for p in pending if _fresh(p.created_at)]
    if len(fresh) > 1:
        raise InteractiveActionError("Найдены несколько неподтверждённых планов; отмените их явно.")
    return fresh[0] if fresh else None


async def cancel_interactive_plan(db: AsyncSession, *, actor, plan_id: uuid.UUID) -> dict:
    plan = await db.get(ActionPlan, plan_id, with_for_update=True)
    if plan is None or plan.owner_id != actor.id or not plan.steps_json or \
            any(s.get("source") != PLAN_SOURCE for s in plan.steps_json):
        raise InteractiveActionError("Этот план недоступен.")
    if plan.status != "planned":
        raise InteractiveActionError("План уже обработан.")
    plan.status = "cancelled"
    await db.commit()
    return {"plan_id": str(plan.id), "status": "cancelled"}


async def confirm_interactive_plan(db: AsyncSession, *, actor, plan_id: uuid.UUID) -> dict:
    """Explicit confirmation, single-use action grants, stop on first failed outcome."""
    member, _device = await _owner_device(db, actor)
    plan = await db.get(ActionPlan, plan_id, with_for_update=True)
    if plan is None or plan.owner_id != actor.id or not plan.steps_json or \
            any(s.get("source") != PLAN_SOURCE for s in plan.steps_json):
        raise InteractiveActionError("Этот план недоступен.")
    if plan.status != "planned":
        raise InteractiveActionError("План уже обработан. Повторное выполнение запрещено.")
    if not _fresh(plan.created_at):
        plan.status = "expired"
        await db.commit()
        raise InteractiveActionError("Подтверждение просрочено; повторите команду.")

    actions = (await db.scalars(select(ActionRecord).where(
        ActionRecord.plan_id == plan.id, ActionRecord.owner_id == actor.id,
    ).order_by(ActionRecord.id))).all()
    actions.sort(key=lambda action: action.preconditions_json.get("step_index", -1))
    if [a.preconditions_json.get("step_index") for a in actions] != list(range(len(plan.steps_json))):
        raise InteractiveActionError("Порядок действий повреждён; выполнение заблокировано.")
    if len(actions) != len(plan.steps_json) or len(actions) > MAX_INTERACTIVE_STEPS:
        raise InteractiveActionError("Состав плана изменён; выполнение заблокировано.")
    if any(a.status != "planned" for a in actions):
        raise InteractiveActionError("План содержит ранее обработанные действия.")

    plan.status = "executing"
    await db.commit()
    completed = []
    for action in actions:
        try:
            # Two separate user interactions are required: propose and confirm.
            # Local-owner mode issues an internal, single-use grant without a password.
            raw_token, _row = await issue_action_confirmation(
                db, action=action, member_id=actor.id,
            )
            confirmed = await consume_action_confirmation(
                db, action=action, member_id=actor.id, raw_token=raw_token,
            )
            action = await execute_action(db, action=action, actor=member, confirmed=confirmed)
            await db.commit()
        except ActionBlockedError as exc:
            plan.status = "blocked"
            await db.commit()
            return {"plan_id": str(plan.id), "status": "blocked",
                    "completed": completed, "error": str(exc)}
        except Exception:
            await db.rollback()
            plan = await db.get(ActionPlan, plan_id)
            plan.status = "failed"
            await db.commit()
            raise
        if action.status != "completed":
            plan.status = "failed"
            await db.commit()
            return {"plan_id": str(plan.id), "status": "failed",
                    "completed": completed, "error": action.result_json}
        completed.append({"action_id": str(action.id), "capability": action.capability,
                          "result": action.result_json})
    plan.status = "completed"
    await db.commit()
    return {"plan_id": str(plan.id), "status": "completed", "completed": completed}
