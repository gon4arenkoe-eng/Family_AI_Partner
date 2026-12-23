from dataclasses import dataclass

from .models import Task, WorkStatus


@dataclass(frozen=True)
class AntiProcrastinationPlan:
    state: str
    why: str
    minimum_viable_action: str
    execute: str
    measure: str


def build_recovery_plan(task: Task) -> AntiProcrastinationPlan:
    why = task.stalled_reason or "reason_not_recorded"
    minimum = task.minimum_viable_action or f"Spend 10 minutes starting: {task.title}"
    return AntiProcrastinationPlan(
        state=WorkStatus.STALLED.value,
        why=why,
        minimum_viable_action=minimum,
        execute=minimum,
        measure="Record whether the minimum viable action was completed and what changed.",
    )
