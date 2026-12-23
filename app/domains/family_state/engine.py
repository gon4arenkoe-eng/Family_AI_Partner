from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.goals.models import Commitment, Goal, Project, Task, WorkStatus
from app.domains.identity.models import Member
from app.domains.identity.service import Actor
from app.domains.privacy.policy_engine import may_read

from .models import (
    FamilyLoadSignal,
    FamilyRitual,
    FamilyStateProjection,
    Relationship,
    ResponsibilityAssignment,
)

ALLOWED_SIGNAL_SOURCES = frozenset({"explicit", "observable", "historical_pattern"})


@dataclass(frozen=True)
class LoadSummary:
    score: float | None
    confidence: float
    signal_count: int


def normalized_pair(a: uuid.UUID, b: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    if a == b:
        raise ValueError("Relationship requires two distinct members")
    return (a, b) if a.int < b.int else (b, a)


def summarize_load(signals: list[FamilyLoadSignal], now: datetime | None = None) -> LoadSummary:
    now = now or datetime.now(timezone.utc)
    active = [s for s in signals if s.expires_at is None or s.expires_at > now]
    if not active:
        return LoadSummary(score=None, confidence=0.0, signal_count=0)
    total_weight = sum(max(0.0, min(1.0, s.confidence)) for s in active)
    if total_weight <= 0:
        return LoadSummary(score=None, confidence=0.0, signal_count=len(active))
    score = sum(s.value * s.confidence for s in active) / total_weight
    confidence = min(1.0, total_weight / max(1, len(active)))
    return LoadSummary(score=round(score, 4), confidence=round(confidence, 4), signal_count=len(active))


async def _visible_load_signals(db: AsyncSession, actor: Actor) -> list[FamilyLoadSignal]:
    rows = (
        await db.scalars(
            select(FamilyLoadSignal)
            .where(FamilyLoadSignal.family_id == actor.family_id)
            .order_by(FamilyLoadSignal.detected_at.desc())
        )
    ).all()
    visible: list[FamilyLoadSignal] = []
    for row in rows:
        if await may_read(db, actor.id, row.owner_id, row.privacy_domain):
            visible.append(row)
    return visible


async def _visible_goals(db: AsyncSession, actor: Actor) -> list[Goal]:
    member_ids = list(
        (await db.scalars(select(Member.id).where(Member.family_id == actor.family_id))).all()
    )
    rows = list((await db.scalars(select(Goal).where(Goal.owner_id.in_(member_ids)))).all())
    visible: list[Goal] = []
    for row in rows:
        if await may_read(db, actor.id, row.owner_id, row.privacy_domain):
            visible.append(row)
    return visible


async def _visible_responsibilities(
    db: AsyncSession, actor: Actor
) -> list[ResponsibilityAssignment]:
    rows = list(
        (
            await db.scalars(
                select(ResponsibilityAssignment).where(
                    ResponsibilityAssignment.family_id == actor.family_id
                )
            )
        ).all()
    )
    visible: list[ResponsibilityAssignment] = []
    for row in rows:
        if await may_read(db, actor.id, row.member_id, row.privacy_domain):
            visible.append(row)
    return visible


async def family_state_for_actor(db: AsyncSession, actor: Actor) -> dict:
    members = list(
        (await db.scalars(select(Member).where(Member.family_id == actor.family_id))).all()
    )
    relationships = list(
        (
            await db.scalars(
                select(Relationship).where(Relationship.family_id == actor.family_id)
            )
        ).all()
    )
    rituals = list(
        (
            await db.scalars(
                select(FamilyRitual).where(
                    FamilyRitual.family_id == actor.family_id,
                    FamilyRitual.active.is_(True),
                )
            )
        ).all()
    )
    responsibilities = await _visible_responsibilities(db, actor)
    signals = await _visible_load_signals(db, actor)
    goals = await _visible_goals(db, actor)

    active_goal_ids = [g.id for g in goals if g.status == WorkStatus.ACTIVE.value]
    stalled_tasks = 0
    open_commitments = 0
    if active_goal_ids:
        task_rows = list(
            (
                await db.scalars(
                    select(Task)
                    .join(Project, Project.id == Task.project_id)
                    .where(
                        Project.goal_id.in_(active_goal_ids),
                        Task.status.in_([WorkStatus.STALLED.value, WorkStatus.BLOCKED.value]),
                    )
                )
            ).all()
        )
        stalled_tasks = len(task_rows)

    visible_owner_ids = {g.owner_id for g in goals} | {actor.id}
    if visible_owner_ids:
        open_commitments = len(
                (
                    await db.scalars(
                        select(Commitment).where(
                            Commitment.owner_id.in_(visible_owner_ids),
                            Commitment.status == "open",
                        )
                    )
                ).all()
            )

    load = summarize_load(signals)
    explicit_emotional = [
        {
            "owner_id": str(s.owner_id),
            "signal_type": s.signal_type,
            "value": s.value,
            "confidence": s.confidence,
        }
        for s in signals
        if s.source_type == "explicit"
        and s.signal_type in {"fatigue", "stress", "mood_low", "mood_high", "overload"}
    ]

    projection = {
        "family_id": str(actor.family_id),
        "member_count": len(members),
        "relationship_count": len(relationships),
        "active_ritual_count": len(rituals),
        "visible_responsibility_count": len(responsibilities),
        "visible_active_goal_count": sum(g.status == WorkStatus.ACTIVE.value for g in goals),
        "visible_open_commitment_count": open_commitments,
        "visible_stalled_or_blocked_task_count": stalled_tasks,
        "load": {
            "score": load.score,
            "confidence": load.confidence,
            "signal_count": load.signal_count,
        },
        "explicit_emotional_context": explicit_emotional,
        "uncertainty": {
            "relationship_inference_policy": "no_mind_reading",
            "accepted_evidence": sorted(ALLOWED_SIGNAL_SOURCES),
            "load_unknown": load.score is None,
        },
    }

    # Persist only actor-neutral/safe aggregate. Actor-specific visible details never enter this cache.
    safe_cache = {
        "member_count": len(members),
        "relationship_count": len(relationships),
        "active_ritual_count": len(rituals),
    }
    row = await db.get(FamilyStateProjection, actor.family_id)
    if row is None:
        db.add(FamilyStateProjection(family_id=actor.family_id, current_context_json=safe_cache))
    else:
        row.current_context_json = safe_cache
    await db.flush()
    return projection
