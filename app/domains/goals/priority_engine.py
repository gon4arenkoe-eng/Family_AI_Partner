from dataclasses import dataclass
from datetime import datetime, timezone

from .models import Task, WorkStatus


@dataclass(frozen=True)
class PriorityFactors:
    goal_alignment: float
    deadline_urgency: float
    risk: float
    resource_fit: float
    dependency_readiness: float
    opportunity_cost: float


@dataclass(frozen=True)
class PriorityResult:
    score: float
    factors: PriorityFactors
    rationale: list[str]


def deadline_urgency(deadline: datetime | None, now: datetime | None = None) -> float:
    if deadline is None:
        return 0.25
    now = now or datetime.now(timezone.utc)
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)
    hours = (deadline - now).total_seconds() / 3600
    if hours <= 0:
        return 1.0
    if hours <= 24:
        return 0.95
    if hours <= 72:
        return 0.8
    if hours <= 168:
        return 0.6
    if hours <= 720:
        return 0.4
    return 0.2


def resource_fit(effort_hours: float, available_hours: float) -> float:
    if effort_hours <= 0:
        return 1.0
    if available_hours <= 0:
        return 0.0
    return min(1.0, available_hours / effort_hours)


def evaluate_task(
    task: Task,
    *,
    dependencies_done: bool,
    now: datetime | None = None,
) -> PriorityResult:
    factors = PriorityFactors(
        goal_alignment=task.goal_alignment,
        deadline_urgency=deadline_urgency(task.deadline, now),
        risk=task.risk,
        resource_fit=resource_fit(task.effort_hours, task.available_resource_hours),
        dependency_readiness=1.0 if dependencies_done else 0.0,
        opportunity_cost=task.opportunity_cost,
    )

    score = (
        factors.goal_alignment * 0.30
        + factors.deadline_urgency * 0.25
        + factors.risk * 0.15
        + factors.resource_fit * 0.10
        + factors.dependency_readiness * 0.10
        + factors.opportunity_cost * 0.10
    )

    if task.status == WorkStatus.BLOCKED.value:
        score *= 0.20
    if task.status == WorkStatus.STALLED.value:
        score *= 0.85

    rationale = [
        f"goal_alignment={factors.goal_alignment:.2f}",
        f"deadline_urgency={factors.deadline_urgency:.2f}",
        f"risk={factors.risk:.2f}",
        f"resource_fit={factors.resource_fit:.2f}",
        f"dependency_readiness={factors.dependency_readiness:.2f}",
        f"opportunity_cost={factors.opportunity_cost:.2f}",
    ]

    return PriorityResult(score=round(score, 6), factors=factors, rationale=rationale)
