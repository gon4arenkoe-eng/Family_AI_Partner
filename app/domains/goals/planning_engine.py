from dataclasses import dataclass

from .models import Project, Task, WorkStatus


@dataclass(frozen=True)
class PlanStep:
    task_id: str
    title: str


def next_actions(project: Project, tasks: list[Task]) -> list[PlanStep]:
    candidates = [
        task
        for task in tasks
        if task.project_id == project.id
        and task.status in {WorkStatus.ACTIVE.value, WorkStatus.STALLED.value}
    ]
    return [PlanStep(task_id=str(task.id), title=task.title) for task in candidates]
