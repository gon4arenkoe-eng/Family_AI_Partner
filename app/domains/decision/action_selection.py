from dataclasses import dataclass


@dataclass(frozen=True)
class ActionSelection:
    action: str
    reason: str


def choose_action(
    *,
    top_utility: float,
    key_uncertainty_importance: float,
    value_of_information: float,
    wait_threshold: float = 0.75,
) -> ActionSelection:
    if key_uncertainty_importance >= wait_threshold and value_of_information > 0:
        return ActionSelection(
            action="wait",
            reason="High-impact uncertainty has positive value of information; gather information first.",
        )
    if top_utility <= 0:
        return ActionSelection(action="wait", reason="No option currently has positive expected utility.")
    return ActionSelection(action="act", reason="Best evaluated option is actionable under current evidence.")
