from app.domains.learning.metrics import compare_metrics

REQUIRED_VALIDATION_STAGES = ("backtest", "oos", "stress_test")


def evaluate_experiment(
    *,
    before: dict[str, float],
    after: dict[str, float],
    directions: dict[str, str],
    weights: dict[str, float],
    stage_results: dict[str, bool],
    significance: float,
) -> dict:
    comparison = compare_metrics(before, after, directions, weights)
    stages_pass = all(stage_results.get(stage) is True for stage in REQUIRED_VALIDATION_STAGES)
    validated = stages_pass and comparison.improved and significance >= 0.80
    return {
        "before": before,
        "after": after,
        "directions": directions,
        "metric_deltas": comparison.deltas,
        "weighted_delta": comparison.weighted_delta,
        "improved": comparison.improved,
        "stage_results": stage_results,
        "stages_pass": stages_pass,
        "heldout_validation": bool(stage_results.get("oos")),
        "validated": validated,
    }
