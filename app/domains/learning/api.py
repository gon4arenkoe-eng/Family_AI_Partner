import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.session import get_db
from app.domains.decision.models import DecisionOverride, DecisionRecord
from app.domains.identity.service import ActorHeader, resolve_actor

from .experiment_engine import evaluate_experiment
from .feedback_loop import record_expected_vs_actual
from .hypothesis_engine import structure_hypothesis
from .metrics import detect_goal_drift
from .models import (
    Experiment,
    FeedbackSignal,
    Hypothesis,
    LearnedRule,
    LearningError,
    MetricObservation,
    RuleTransition,
)
from .rule_lifecycle import validate_transition

router = APIRouter(tags=["learning"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


class OutcomeCreate(BaseModel):
    capability: str = Field(min_length=1, max_length=160)
    decision_ref: str | None = Field(default=None, max_length=255)
    action_ref: str | None = Field(default=None, max_length=255)
    expected: dict
    actual: dict


class FeedbackCreate(BaseModel):
    decision_ref: str | None = Field(default=None, max_length=255)
    source_ref: str = Field(min_length=1, max_length=255)
    signal_type: str = Field(pattern="^(explicit_feedback|override|acceptance)$")
    domain: str = Field(default="general", min_length=1, max_length=120)
    value: float = Field(ge=-1, le=1)
    metadata: dict = Field(default_factory=dict)


class HypothesisCreate(BaseModel):
    source_error_id: uuid.UUID | None = None
    description: str = Field(min_length=1)
    mechanism: str = Field(min_length=1)
    predicted_effect: dict
    scope: dict = Field(default_factory=dict)
    uncertainty: float = Field(default=0.5, ge=0, le=1)
    impact: float = Field(default=0.5, ge=0, le=1)
    information_cost: float = Field(default=0.0, ge=0, le=1)


class ExperimentCreate(BaseModel):
    hypothesis_id: uuid.UUID
    control_group: dict
    treatment_group: dict
    metrics: dict
    objective_weights: dict[str, float] = Field(default_factory=dict)
    mode: str = Field(default="offline", pattern="^(online|offline)$")


class ExperimentEvaluation(BaseModel):
    before: dict[str, float]
    after: dict[str, float]
    directions: dict[str, str] = Field(default_factory=dict)
    stage_results: dict[str, bool]
    significance: float = Field(ge=0, le=1)
    sample_size_before: int = Field(gt=0)
    sample_size_after: int = Field(gt=0)
    capability: str = Field(min_length=1, max_length=160)


class HypothesisTransition(BaseModel):
    target_status: str = Field(pattern="^(testing|validated|rejected)$")


class RuleCreate(BaseModel):
    hypothesis_id: uuid.UUID
    experiment_id: uuid.UUID
    capability: str = Field(min_length=1, max_length=160)
    rule_definition: dict
    scope: dict = Field(default_factory=dict)


class RuleTransitionCreate(BaseModel):
    target_status: str = Field(pattern="^(validated|active|deprecated)$")
    reason: str = Field(min_length=1)


class DriftCheck(BaseModel):
    target: dict[str, float]
    actual: dict[str, float]
    tolerances: dict[str, float] = Field(default_factory=dict)


async def _owned(db: AsyncSession, model, object_id: uuid.UUID, owner_id: uuid.UUID):
    row = await db.scalar(select(model).where(model.id == object_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Learning object not found")
    if row.owner_id != owner_id:
        raise HTTPException(status_code=403, detail="Learning object is private to its owner")
    return row


@router.post("/learning/outcomes")
async def record_outcome(body: OutcomeCreate, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    comparison, error = await record_expected_vs_actual(
        db,
        owner_id=actor.id,
        capability=body.capability,
        decision_ref=body.decision_ref,
        action_ref=body.action_ref,
        expected=body.expected,
        actual=body.actual,
    )
    await db.commit()
    return {
        "comparison_id": str(comparison.id),
        "deviation_score": comparison.deviation_score,
        "significant_error": error is not None,
        "error_id": str(error.id) if error else None,
    }


@router.post("/learning/feedback")
async def create_feedback(body: FeedbackCreate, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    signal = FeedbackSignal(
        owner_id=actor.id,
        decision_ref=body.decision_ref,
        source_ref=body.source_ref,
        signal_type=body.signal_type,
        domain=body.domain,
        value=body.value,
        metadata_json=body.metadata,
    )
    db.add(signal)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Feedback signal already ingested") from exc
    return {"id": str(signal.id), "signal_type": signal.signal_type, "value": signal.value}


@router.post("/learning/overrides/ingest")
async def ingest_overrides(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = (
        await db.scalars(
            select(DecisionOverride)
            .join(DecisionRecord, DecisionRecord.id == DecisionOverride.decision_id)
            .where(DecisionOverride.member_id == actor.id, DecisionRecord.owner_id == actor.id)
        )
    ).all()
    created = 0
    for row in rows:
        source_ref = f"override:{row.id}"
        exists = await db.scalar(
            select(FeedbackSignal).where(
                FeedbackSignal.owner_id == actor.id,
                FeedbackSignal.source_ref == source_ref,
                FeedbackSignal.signal_type == "override",
            )
        )
        if exists is None:
            db.add(
                FeedbackSignal(
                    owner_id=actor.id,
                    decision_ref=str(row.decision_id),
                    source_ref=source_ref,
                    signal_type="override",
                    domain="general",
                    value=-1.0,
                    metadata_json={"reason": row.reason, "user_choice": row.user_choice},
                )
            )
            created += 1
    await db.commit()
    return {"ingested": created, "seen": len(rows)}


@router.get("/learning/errors")
async def list_errors(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = (await db.scalars(select(LearningError).where(LearningError.owner_id == actor.id))).all()
    return [
        {
            "id": str(row.id),
            "source_ref": row.source_ref,
            "category": row.category,
            "root_cause_hypothesis": row.root_cause_hypothesis,
            "required_question": row.required_question,
            "severity": row.severity,
        }
        for row in rows
    ]


@router.post("/learning/hypotheses")
async def create_hypothesis(body: HypothesisCreate, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    if body.source_error_id is not None:
        await _owned(db, LearningError, body.source_error_id, actor.id)
    structured = structure_hypothesis(
        description=body.description,
        mechanism=body.mechanism,
        predicted_effect=body.predicted_effect,
        scope=body.scope,
        uncertainty=body.uncertainty,
        impact=body.impact,
        information_cost=body.information_cost,
    )
    row = Hypothesis(
        owner_id=actor.id,
        source_error_id=body.source_error_id,
        description=structured["description"],
        mechanism=structured["mechanism"],
        predicted_effect_json=structured["predicted_effect"],
        scope_json=structured["scope"],
        uncertainty=structured["uncertainty"],
        value_of_information=structured["value_of_information"],
        status="proposed",
    )
    db.add(row)
    await db.commit()
    return {"id": str(row.id), "status": row.status, "value_of_information": row.value_of_information}


@router.post("/learning/hypotheses/{hypothesis_id}/transition")
async def transition_hypothesis(
    hypothesis_id: uuid.UUID,
    body: HypothesisTransition,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    row = await _owned(db, Hypothesis, hypothesis_id, actor.id)
    allowed = {"proposed": {"testing", "rejected"}, "testing": {"validated", "rejected"}}
    if body.target_status not in allowed.get(row.status, set()):
        raise HTTPException(status_code=409, detail=f"Invalid hypothesis transition: {row.status} -> {body.target_status}")
    if body.target_status == "validated":
        experiments = (await db.scalars(select(Experiment).where(Experiment.hypothesis_id == row.id))).all()
        if not any(exp.status == "validated" for exp in experiments):
            raise HTTPException(status_code=409, detail="Hypothesis requires a validated experiment")
    row.status = body.target_status
    await db.commit()
    return {"id": str(row.id), "status": row.status}


@router.post("/learning/experiments")
async def create_experiment(body: ExperimentCreate, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    hypothesis = await _owned(db, Hypothesis, body.hypothesis_id, actor.id)
    if hypothesis.status not in {"proposed", "testing"}:
        raise HTTPException(status_code=409, detail="Hypothesis is not testable")
    row = Experiment(
        owner_id=actor.id,
        hypothesis_id=hypothesis.id,
        control_group_def_json=body.control_group,
        treatment_group_def_json=body.treatment_group,
        metrics_json=body.metrics,
        objective_weights_json=body.objective_weights,
        mode=body.mode,
        status="running",
    )
    hypothesis.status = "testing"
    db.add(row)
    await db.commit()
    return {"id": str(row.id), "status": row.status, "mode": row.mode}


@router.post("/learning/experiments/{experiment_id}/evaluate")
async def evaluate(
    experiment_id: uuid.UUID,
    body: ExperimentEvaluation,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    row = await _owned(db, Experiment, experiment_id, actor.id)
    result = evaluate_experiment(
        before=body.before,
        after=body.after,
        directions=body.directions,
        weights=row.objective_weights_json,
        stage_results=body.stage_results,
        significance=body.significance,
    )
    row.result_json = result
    row.significance = body.significance
    row.status = "validated" if result["validated"] else "rejected"
    row.end_at = datetime.now(timezone.utc)
    db.add(MetricObservation(owner_id=actor.id, capability=body.capability, phase="before", metrics_json=body.before, sample_size=body.sample_size_before))
    db.add(MetricObservation(owner_id=actor.id, capability=body.capability, phase="after", metrics_json=body.after, sample_size=body.sample_size_after))
    await db.commit()
    return {"id": str(row.id), "status": row.status, **result}


@router.post("/learning/rules")
async def create_rule(body: RuleCreate, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    hypothesis = await _owned(db, Hypothesis, body.hypothesis_id, actor.id)
    experiment = await _owned(db, Experiment, body.experiment_id, actor.id)
    if hypothesis.status != "validated" or experiment.status != "validated" or experiment.hypothesis_id != hypothesis.id:
        raise HTTPException(status_code=409, detail="Rule requires a validated hypothesis and its validated experiment")
    row = LearnedRule(
        owner_id=actor.id,
        hypothesis_id=hypothesis.id,
        experiment_id=experiment.id,
        capability=body.capability,
        rule_definition_json=body.rule_definition,
        scope_json=body.scope,
        status="experimental",
    )
    db.add(row)
    await db.commit()
    return {"id": str(row.id), "status": row.status}


@router.post("/learning/rules/{rule_id}/transition")
async def transition_rule(
    rule_id: uuid.UUID,
    body: RuleTransitionCreate,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    row = await _owned(db, LearnedRule, rule_id, actor.id)
    try:
        validate_transition(row.status, body.target_status)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    old = row.status
    row.status = body.target_status
    if row.status == "active":
        row.activated_at = datetime.now(timezone.utc)
    if row.status == "deprecated":
        row.deactivated_at = datetime.now(timezone.utc)
    db.add(RuleTransition(rule_id=row.id, actor_id=actor.id, from_status=old, to_status=row.status, reason=body.reason))
    await db.commit()
    return {"id": str(row.id), "from_status": old, "status": row.status}


@router.get("/learning/rules")
async def list_rules(db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = (await db.scalars(select(LearnedRule).where(LearnedRule.owner_id == actor.id))).all()
    return [
        {"id": str(row.id), "capability": row.capability, "status": row.status, "scope": row.scope_json, "rule_definition": row.rule_definition_json}
        for row in rows
    ]


@router.get("/metrics/before-after/{capability}")
async def before_after(capability: str, db: DbSession, actor_header: ActorHeader = None):
    actor = await resolve_actor(db, actor_header)
    rows = (
        await db.scalars(
            select(MetricObservation).where(
                MetricObservation.owner_id == actor.id,
                MetricObservation.capability == capability,
            )
        )
    ).all()
    before = [row for row in rows if row.phase == "before"]
    after = [row for row in rows if row.phase == "after"]
    return {
        "capability": capability,
        "before": [{"metrics": row.metrics_json, "sample_size": row.sample_size} for row in before],
        "after": [{"metrics": row.metrics_json, "sample_size": row.sample_size} for row in after],
        "objective_measurement": bool(before and after),
    }


@router.post("/learning/goal-drift/check")
async def goal_drift(body: DriftCheck, db: DbSession, actor_header: ActorHeader = None):
    await resolve_actor(db, actor_header)
    return detect_goal_drift(body.target, body.actual, body.tolerances)
