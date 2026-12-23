from dataclasses import dataclass


@dataclass(frozen=True)
class MetricComparison:
    deltas: dict[str, float]
    weighted_delta: float
    improved: bool


def compare_metrics(
    before: dict[str, float],
    after: dict[str, float],
    directions: dict[str, str] | None = None,
    weights: dict[str, float] | None = None,
) -> MetricComparison:
    directions = directions or {}
    keys = sorted(set(before) & set(after))
    if not keys:
        raise ValueError("At least one shared metric is required")

    deltas: dict[str, float] = {}
    for key in keys:
        raw = float(after[key]) - float(before[key])
        deltas[key] = -raw if directions.get(key) == "lower_better" else raw

    effective_weights = {key: max(0.0, float((weights or {}).get(key, 1.0))) for key in keys}
    total_weight = sum(effective_weights.values()) or float(len(keys))
    weighted_delta = sum(deltas[key] * effective_weights[key] for key in keys) / total_weight
    return MetricComparison(deltas=deltas, weighted_delta=weighted_delta, improved=weighted_delta > 0)


def value_of_information(*, uncertainty: float, impact: float, information_cost: float) -> float:
    return max(0.0, min(1.0, uncertainty * impact - information_cost))


def detect_goal_drift(
    target: dict[str, float],
    actual: dict[str, float],
    tolerances: dict[str, float] | None = None,
) -> dict:
    tolerances = tolerances or {}
    deviations: dict[str, float] = {}
    drifted: list[str] = []
    for key in sorted(set(target) & set(actual)):
        deviation = abs(float(actual[key]) - float(target[key]))
        deviations[key] = deviation
        if deviation > float(tolerances.get(key, 0.10)):
            drifted.append(key)
    return {
        "drift_detected": bool(drifted),
        "drifted_metrics": drifted,
        "deviations": deviations,
        "max_deviation": max(deviations.values(), default=0.0),
    }
