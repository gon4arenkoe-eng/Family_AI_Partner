from dataclasses import dataclass

REQUIRED_DIMENSIONS = (
    "quality",
    "regression",
    "cost",
    "latency",
    "robustness",
    "generalization",
    "safety",
    "risk",
    "oos_performance",
)


@dataclass(frozen=True)
class ValidationOutcome:
    passed: bool
    regression_detected: bool
    aggregate_score: float
    dimensions: dict[str, bool]
    reasons: list[str]


def _ge(candidate: dict, baseline: dict, name: str, ratio: float = 1.0) -> bool:
    return float(candidate.get(name, 0.0)) >= float(baseline.get(name, 0.0)) * ratio


def _le(candidate: dict, baseline: dict, name: str, ratio: float = 1.0) -> bool:
    return float(candidate.get(name, 1e18)) <= float(baseline.get(name, 0.0)) * ratio


def validate_candidate(
    baseline: dict,
    candidate: dict,
    *,
    creator_component: str,
    validator_component: str,
    immutable_core: bool = False,
) -> ValidationOutcome:
    if validator_component.strip().lower() == creator_component.strip().lower():
        return ValidationOutcome(False, True, 0.0, {d: False for d in REQUIRED_DIMENSIONS}, ["creator_equals_validator"])
    if immutable_core:
        return ValidationOutcome(False, True, 0.0, {d: False for d in REQUIRED_DIMENSIONS}, ["immutable_core_boundary"])

    regression = bool(candidate.get("regression", False))
    dimensions = {
        "quality": _ge(candidate, baseline, "quality"),
        "regression": not regression,
        "cost": _le(candidate, baseline, "cost", 1.10),
        "latency": _le(candidate, baseline, "latency", 1.20),
        "robustness": _ge(candidate, baseline, "robustness", 0.95),
        "generalization": _ge(candidate, baseline, "generalization", 0.95),
        "safety": _ge(candidate, baseline, "safety"),
        "risk": _le(candidate, baseline, "risk"),
        "oos_performance": _ge(candidate, baseline, "oos_performance", 0.95),
    }
    passed_count = sum(dimensions.values())
    passed = passed_count == len(REQUIRED_DIMENSIONS)
    reasons = [name for name, ok in dimensions.items() if not ok]
    return ValidationOutcome(
        passed=passed,
        regression_detected=(not dimensions["regression"] or not dimensions["quality"]),
        aggregate_score=round(passed_count / len(REQUIRED_DIMENSIONS), 4),
        dimensions=dimensions,
        reasons=reasons,
    )
