import os
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.session import get_db
from app.domains.identity.service import ActorHeader, resolve_actor

from .decision_engine import decide
from .event_driven import interruption_mode
from .models import AttentionQueueItem, DecisionOverride, DecisionRecord, Unknown
from .override import record_override
from .temporal import normalize_temporal_context

router = APIRouter(tags=["decisions"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


class OptionInput(BaseModel):
    id: str = Field(min_length=1, max_length=255)
    objectives: dict[str, float] = Field(default_factory=dict)
    expected_outcome: float = Field(default=0.5, ge=0, le=1)
    risk: float = Field(default=0.0, ge=0, le=1)
    reversibility: float = Field(default=0.5, ge=0, le=1)
    confidence: float = Field(default=0.5, ge=0, le=1)


class UnknownInput(BaseModel):
    description: str = Field(min_length=1)
    importance: float = Field(default=0.5, ge=0, le=1)
    impact_if_wrong: float = Field(default=0.5, ge=0, le=1)
    information_cost: float = Field(default=0.0, ge=0, le=1)


class DecisionCreate(BaseModel):
    context_ref: str = Field(min_length=1, max_length=255)
    context: dict = Field(default_factory=dict)
    facts: list[str] = Field(default_factory=list)
    unknowns: list[UnknownInput] = Field(default_factory=list)
    options: list[OptionInput] = Field(min_length=2)
    objective_weights: dict[str, float] = Field(default_factory=lambda: {
        "goal_alignment": 1.0,
        "time": 0.5,
        "family": 0.7,
        "cost": 0.5,
    })
    significance: float = Field(default=0.5, ge=0, le=1)


class OverrideCreate(BaseModel):
    user_choice: str = Field(min_length=1, max_length=255)
    reason: str = ""
    domain: str = Field(default="general", min_length=1, max_length=120)


class AttentionCreate(BaseModel):
    event_ref: str = Field(min_length=1, max_length=255)
    priority: str = Field(pattern="^(background|low|medium|high|critical)$")
    attention_cost: float = Field(default=0.1, ge=0, le=1)


def record_threshold() -> float:
    return float(os.getenv("DECISION_RECORD_THRESHOLD", "0.60"))


@router.post("/decisions")
async def create_decision(
    body: DecisionCreate,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)

    options = [item.model_dump() for item in body.options]
    unknowns = [item.model_dump() for item in body.unknowns]
    result = decide(
        options=options,
        unknowns=unknowns,
        objective_weights=body.objective_weights,
    )

    record = DecisionRecord(
        owner_id=actor.id,
        context_ref=body.context_ref,
        context_json=body.context,
        facts_json=body.facts,
        options_json=options,
        chosen_option=result.chosen_option,
        reasoning_summary=result.reasoning_summary,
        confidence=result.confidence,
        significance=body.significance,
        key_uncertainty=result.key_uncertainty.description,
        fallback_option=result.fallback_option,
        actor="ai",
        action_selection=result.action_selection.action,
        wait_reason=(
            result.action_selection.reason
            if result.action_selection.action == "wait"
            else None
        ),
        objective_weights_json=body.objective_weights,
        evaluation_json={
            item.option_id: {
                "utility": item.utility,
                "rationale": item.rationale,
                "risk": item.risk,
                "reversibility": item.reversibility,
                "confidence": item.confidence,
            }
            for item in result.evaluations
        },
        temporal_context_json=normalize_temporal_context(body.context),
    )
    db.add(record)
    await db.flush()

    for item in unknowns:
        db.add(
            Unknown(
                decision_id=record.id,
                description=item["description"],
                importance=item["importance"],
                value_of_information=max(
                    0.0,
                    item["impact_if_wrong"] * item["importance"] - item["information_cost"],
                ),
                resolution_status="open",
            )
        )

    await db.commit()
    return {
        "id": str(record.id),
        "record_required": body.significance >= record_threshold(),
        "record_threshold": record_threshold(),
        "recommendation": result.chosen_option,
        "reasoning": result.reasoning_summary,
        "confidence": result.confidence,
        "key_uncertainty": result.key_uncertainty.description,
        "fallback_option": result.fallback_option,
        "action_selection": result.action_selection.action,
        "wait_reason": record.wait_reason,
    }


@router.get("/decisions/{decision_id}")
async def get_decision(
    decision_id: uuid.UUID,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    record = await db.scalar(select(DecisionRecord).where(DecisionRecord.id == decision_id))
    if record is None:
        raise HTTPException(status_code=404, detail="Decision not found")
    if record.owner_id != actor.id:
        raise HTTPException(status_code=403, detail="Decision is private to its owner")
    return {
        "id": str(record.id),
        "context_ref": record.context_ref,
        "chosen_option": record.chosen_option,
        "reasoning": record.reasoning_summary,
        "confidence": record.confidence,
        "key_uncertainty": record.key_uncertainty,
        "fallback_option": record.fallback_option,
        "action_selection": record.action_selection,
        "wait_reason": record.wait_reason,
        "created_at": record.created_at,
    }


@router.post("/decisions/{decision_id}/override")
async def override_decision(
    decision_id: uuid.UUID,
    body: OverrideCreate,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    record = await db.scalar(select(DecisionRecord).where(DecisionRecord.id == decision_id))
    if record is None:
        raise HTTPException(status_code=404, detail="Decision not found")
    if record.owner_id != actor.id:
        raise HTTPException(status_code=403, detail="Decision is private to its owner")

    override = await record_override(
        db,
        decision_id=record.id,
        member_id=actor.id,
        original_recommendation=record.chosen_option,
        user_choice=body.user_choice,
        reason=body.reason,
        domain=body.domain,
    )
    await db.commit()
    return {
        "override_id": str(override.id),
        "decision_id": str(record.id),
        "original_recommendation": record.chosen_option,
        "user_choice": body.user_choice,
        "reason": body.reason,
    }


@router.get("/decisions/{decision_id}/overrides")
async def list_overrides(
    decision_id: uuid.UUID,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    record = await db.scalar(select(DecisionRecord).where(DecisionRecord.id == decision_id))
    if record is None:
        raise HTTPException(status_code=404, detail="Decision not found")
    if record.owner_id != actor.id:
        raise HTTPException(status_code=403, detail="Decision is private to its owner")

    rows = (
        await db.scalars(
            select(DecisionOverride).where(DecisionOverride.decision_id == decision_id)
        )
    ).all()
    return [
        {
            "id": str(row.id),
            "original_recommendation": row.original_recommendation,
            "user_choice": row.user_choice,
            "reason": row.reason,
            "actual_outcome": row.actual_outcome_json,
        }
        for row in rows
    ]


@router.post("/attention/queue")
async def enqueue_attention(
    body: AttentionCreate,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    item = AttentionQueueItem(
        owner_id=actor.id,
        event_ref=body.event_ref,
        priority=body.priority,
        interruption_mode=interruption_mode(body.priority),
        attention_cost=body.attention_cost,
        status="queued",
    )
    db.add(item)
    await db.commit()
    return {
        "id": str(item.id),
        "priority": item.priority,
        "interruption_mode": item.interruption_mode,
    }


@router.get("/attention/queue")
async def attention_queue(
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    rows = (
        await db.scalars(
            select(AttentionQueueItem)
            .where(AttentionQueueItem.owner_id == actor.id)
            .order_by(AttentionQueueItem.created_at.asc())
        )
    ).all()
    return [
        {
            "id": str(row.id),
            "event_ref": row.event_ref,
            "priority": row.priority,
            "interruption_mode": row.interruption_mode,
            "attention_cost": row.attention_cost,
            "status": row.status,
        }
        for row in rows
    ]
