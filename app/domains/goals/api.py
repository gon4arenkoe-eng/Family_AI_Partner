import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.session import get_db
from app.domains.identity.service import ActorHeader, resolve_actor

from .anti_procrastination import build_recovery_plan
from .models import (
    Commitment,
    CommitmentStatus,
    Goal,
    HierarchyLevel,
    Project,
    Task,
    WorkStatus,
)
from .service import ensure_owner_in_family, priorities_for_owner

router = APIRouter(prefix="/goals", tags=["goals"])
DbSession = Annotated[AsyncSession, Depends(get_db)]


class GoalCreate(BaseModel):
    owner_id: uuid.UUID
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    hierarchy_level: HierarchyLevel = HierarchyLevel.L2_STRATEGIC_GOAL
    importance: float = Field(default=0.5, ge=0, le=1)
    target_date: datetime | None = None
    success_criteria: dict = Field(default_factory=dict)
    privacy_domain: str = "goals"


class ProjectCreate(BaseModel):
    owner_id: uuid.UUID
    goal_id: uuid.UUID
    title: str = Field(min_length=1, max_length=255)
    risk: float = Field(default=0.0, ge=0, le=1)
    resource_budget_hours: float = Field(default=0.0, ge=0)
    deadline: datetime | None = None


class TaskCreate(BaseModel):
    owner_id: uuid.UUID
    project_id: uuid.UUID
    title: str = Field(min_length=1, max_length=255)
    deadline: datetime | None = None
    effort_hours: float = Field(default=1.0, ge=0)
    available_resource_hours: float = Field(default=1.0, ge=0)
    risk: float = Field(default=0.0, ge=0, le=1)
    goal_alignment: float = Field(default=0.5, ge=0, le=1)
    opportunity_cost: float = Field(default=0.0, ge=0, le=1)
    dependency_ids: list[uuid.UUID] = Field(default_factory=list)
    status: WorkStatus = WorkStatus.ACTIVE
    stalled_reason: str | None = None
    minimum_viable_action: str | None = None


class CommitmentCreate(BaseModel):
    owner_id: uuid.UUID
    task_id: uuid.UUID
    promise: str = Field(min_length=1)
    due_at: datetime | None = None
    requires_confirmation: bool = False


class TaskStatusUpdate(BaseModel):
    status: WorkStatus
    result_json: dict = Field(default_factory=dict)


@router.post("")
async def create_goal(
    body: GoalCreate,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    await ensure_owner_in_family(db, actor=actor, owner_id=body.owner_id)

    goal = Goal(
        owner_id=body.owner_id,
        title=body.title,
        description=body.description,
        hierarchy_level=body.hierarchy_level.value,
        status=WorkStatus.ACTIVE.value,
        importance=body.importance,
        target_date=body.target_date,
        success_criteria=body.success_criteria,
        privacy_domain=body.privacy_domain,
    )
    db.add(goal)
    await db.commit()
    return {"id": str(goal.id), "hierarchy_level": goal.hierarchy_level}


@router.post("/projects")
async def create_project(
    body: ProjectCreate,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    await ensure_owner_in_family(db, actor=actor, owner_id=body.owner_id)
    goal = await db.scalar(select(Goal).where(Goal.id == body.goal_id))
    if goal is None or goal.owner_id != body.owner_id:
        raise HTTPException(status_code=404, detail="Goal not found")

    project = Project(
        owner_id=body.owner_id,
        goal_id=body.goal_id,
        title=body.title,
        status=WorkStatus.ACTIVE.value,
        risk=body.risk,
        resource_budget_hours=body.resource_budget_hours,
        deadline=body.deadline,
    )
    db.add(project)
    await db.commit()
    return {"id": str(project.id), "hierarchy_level": HierarchyLevel.L3_PROJECT.value}


@router.post("/tasks")
async def create_task(
    body: TaskCreate,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    await ensure_owner_in_family(db, actor=actor, owner_id=body.owner_id)

    project = await db.scalar(select(Project).where(Project.id == body.project_id))
    if project is None or project.owner_id != body.owner_id:
        raise HTTPException(status_code=404, detail="Project not found")

    if body.dependency_ids:
        deps = (
            await db.scalars(select(Task).where(Task.id.in_(body.dependency_ids)))
        ).all()
        if len(deps) != len(body.dependency_ids):
            raise HTTPException(status_code=422, detail="Unknown task dependency")
        if any(dep.owner_id != body.owner_id for dep in deps):
            raise HTTPException(status_code=403, detail="Cross-owner dependency denied")

    task = Task(
        owner_id=body.owner_id,
        project_id=body.project_id,
        title=body.title,
        status=body.status.value,
        deadline=body.deadline,
        effort_hours=body.effort_hours,
        available_resource_hours=body.available_resource_hours,
        risk=body.risk,
        goal_alignment=body.goal_alignment,
        opportunity_cost=body.opportunity_cost,
        dependency_ids=body.dependency_ids,
        stalled_reason=body.stalled_reason,
        minimum_viable_action=body.minimum_viable_action,
    )
    db.add(task)
    await db.commit()
    return {"id": str(task.id), "hierarchy_level": HierarchyLevel.L4_TASK.value}


@router.patch("/tasks/{task_id}/status")
async def update_task_status(
    task_id: uuid.UUID,
    body: TaskStatusUpdate,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    task = await db.scalar(select(Task).where(Task.id == task_id))
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    await ensure_owner_in_family(db, actor=actor, owner_id=task.owner_id)
    task.status = body.status.value
    task.result_json = body.result_json
    await db.commit()
    return {"status": task.status}


@router.post("/commitments")
async def create_commitment(
    body: CommitmentCreate,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    await ensure_owner_in_family(db, actor=actor, owner_id=body.owner_id)
    task = await db.scalar(select(Task).where(Task.id == body.task_id))
    if task is None or task.owner_id != body.owner_id:
        raise HTTPException(status_code=404, detail="Task not found")
    commitment = Commitment(
        owner_id=body.owner_id,
        task_id=body.task_id,
        promise=body.promise,
        due_at=body.due_at,
        status=CommitmentStatus.OPEN.value,
        requires_confirmation=body.requires_confirmation,
    )
    db.add(commitment)
    await db.commit()
    return {"id": str(commitment.id), "status": commitment.status}


@router.get("/priorities/now")
async def what_is_most_important(
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    ranked = await priorities_for_owner(db, owner_id=actor.id)
    if not ranked:
        return {"top": None, "ranked": []}

    payload = []
    for task, project, result in ranked:
        payload.append(
            {
                "task_id": str(task.id),
                "project_id": str(project.id),
                "title": task.title,
                "score": result.score,
                "factors": {
                    "goals": result.factors.goal_alignment,
                    "deadlines": result.factors.deadline_urgency,
                    "risks": result.factors.risk,
                    "resources": result.factors.resource_fit,
                    "dependencies": result.factors.dependency_readiness,
                    "opportunity_cost": result.factors.opportunity_cost,
                },
                "rationale": result.rationale,
            }
        )

    return {
        "question": "What is most important now?",
        "top": payload[0],
        "ranked": payload,
    }


@router.get("/tasks/{task_id}/anti-procrastination")
async def anti_procrastination(
    task_id: uuid.UUID,
    db: DbSession,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    task = await db.scalar(select(Task).where(Task.id == task_id))
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    await ensure_owner_in_family(db, actor=actor, owner_id=task.owner_id)
    if task.status != WorkStatus.STALLED.value:
        raise HTTPException(status_code=409, detail="Task is not stalled")
    plan = build_recovery_plan(task)
    return {
        "state": plan.state,
        "why": plan.why,
        "minimum_viable_action": plan.minimum_viable_action,
        "execute": plan.execute,
        "measure": plan.measure,
    }
