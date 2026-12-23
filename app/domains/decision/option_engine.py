from dataclasses import dataclass


@dataclass(frozen=True)
class OptionEvaluation:
    option_id: str
    utility: float
    expected_outcome: float
    risk: float
    reversibility: float
    confidence: float
    rationale: list[str]


def evaluate_option(option: dict, weights: dict[str, float]) -> OptionEvaluation:
    objectives = option.get("objectives", {})
    weighted = 0.0
    weight_total = 0.0
    for name, weight in weights.items():
        weighted += float(objectives.get(name, 0.0)) * float(weight)
        weight_total += float(weight)

    base_utility = weighted / weight_total if weight_total else 0.0
    risk = float(option.get("risk", 0.0))
    reversibility = float(option.get("reversibility", 0.5))
    confidence = float(option.get("confidence", 0.5))
    expected_outcome = float(option.get("expected_outcome", base_utility))

    utility = (
        base_utility * 0.45
        + expected_outcome * 0.25
        + (1.0 - risk) * 0.15
        + reversibility * 0.10
        + confidence * 0.05
    )

    return OptionEvaluation(
        option_id=str(option["id"]),
        utility=round(utility, 6),
        expected_outcome=expected_outcome,
        risk=risk,
        reversibility=reversibility,
        confidence=confidence,
        rationale=[
            f"multi_objective={base_utility:.2f}",
            f"expected_outcome={expected_outcome:.2f}",
            f"risk={risk:.2f}",
            f"reversibility={reversibility:.2f}",
            f"confidence={confidence:.2f}",
        ],
    )
