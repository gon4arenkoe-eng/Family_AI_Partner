import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.identity.models import Member
from app.domains.identity.service import Actor

from .models import Project, Task, WorkStatus
from .priority_engine import PriorityResult, evaluate_task


async def ensure_owner_in_family(
    db: AsyncSession,
    *,
    actor: Actor,
    owner_id: uuid.UUID,
) -> None:
    member = await db.scalar(select(Member).where(Member.id == owner_id))
    if member is None or member.family_id != actor.family_id:
        raise HTTPException(status_code=404, detail="Owner not found")
    if actor.id != owner_id:
        raise HTTPException(status_code=403, detail="Cannot manage another member's goals")


async def dependency_state(db: AsyncSession, task: Task) -> bool:
    if not task.dependency_ids:
        return True
    deps = (
        await db.scalars(select(Task).where(Task.id.in_(task.dependency_ids)))
    ).all()
    if len(deps) != len(task.dependency_ids):
        return False
    return all(dep.status == WorkStatus.DONE.value for dep in deps)


async def priorities_for_owner(
    db: AsyncSession,
    *,
    owner_id: uuid.UUID,
) -> list[tuple[Task, Project, PriorityResult]]:
    rows = (
        await db.execute(
            select(Task, Project)
            .join(Project, Project.id == Task.project_id)
            .where(
                Task.owner_id == owner_id,
                Task.status.notin_([WorkStatus.DONE.value, WorkStatus.CANCELLED.value]),
            )
        )
    ).all()

    evaluated: list[tuple[Task, Project, PriorityResult]] = []
    for task, project in rows:
        ready = await dependency_state(db, task)
        evaluated.append((task, project, evaluate_task(task, dependencies_done=ready)))

    return sorted(evaluated, key=lambda item: item[2].score, reverse=True)
