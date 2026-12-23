from dataclasses import dataclass

DEVIATION_THRESHOLD = 0.20
REQUIRED_QUESTION = "Почему это произошло и как снизить вероятность повторения?"


@dataclass(frozen=True)
class ErrorAssessment:
    significant: bool
    deviation_score: float
    category: str
    root_cause_hypothesis: str


def outcome_deviation(expected: dict, actual: dict) -> float:
    numeric_keys = [key for key in expected if key in actual and isinstance(expected[key], (int, float)) and isinstance(actual[key], (int, float))]
    if not numeric_keys:
        return 0.0 if expected == actual else 1.0
    diffs = [min(1.0, abs(float(expected[key]) - float(actual[key]))) for key in numeric_keys]
    return sum(diffs) / len(diffs)


def assess_error(expected: dict, actual: dict, *, threshold: float = DEVIATION_THRESHOLD) -> ErrorAssessment:
    deviation = outcome_deviation(expected, actual)
    changed = [key for key in expected if key in actual and expected[key] != actual[key]]
    category = "outcome_deviation" if deviation >= threshold else "within_tolerance"
    root = (
        "Observed outcome diverged from expected values for: " + ", ".join(changed[:8])
        if changed
        else "No material difference between expected and actual outcome was observed."
    )
    return ErrorAssessment(deviation >= threshold, deviation, category, root)
