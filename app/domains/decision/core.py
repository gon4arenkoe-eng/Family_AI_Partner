from dataclasses import dataclass

from .decision_engine import DecisionResult, decide


@dataclass(frozen=True)
class CoreCycleResult:
    observed: bool
    decision: DecisionResult


def run_core_cycle(
    *,
    options: list[dict],
    unknowns: list[dict],
    objective_weights: dict[str, float],
) -> CoreCycleResult:
    return CoreCycleResult(
        observed=True,
        decision=decide(
            options=options,
            unknowns=unknowns,
            objective_weights=objective_weights,
        ),
    )
