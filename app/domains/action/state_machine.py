from enum import StrEnum


class ActionStatus(StrEnum):
    PLANNED = "planned"
    VALIDATED = "validated"
    AUTHORIZED = "authorized"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    FAILED = "failed"
    QUARANTINED = "quarantined"
    BLOCKED = "blocked"


ALLOWED_TRANSITIONS = {
    ActionStatus.PLANNED: {ActionStatus.VALIDATED, ActionStatus.BLOCKED},
    ActionStatus.VALIDATED: {ActionStatus.AUTHORIZED, ActionStatus.BLOCKED},
    ActionStatus.AUTHORIZED: {ActionStatus.EXECUTING, ActionStatus.BLOCKED},
    ActionStatus.EXECUTING: {ActionStatus.VERIFYING, ActionStatus.FAILED},
    ActionStatus.VERIFYING: {
        ActionStatus.COMPLETED,
        ActionStatus.FAILED,
        ActionStatus.QUARANTINED,
    },
}


def may_transition(current: ActionStatus, target: ActionStatus) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, set())
