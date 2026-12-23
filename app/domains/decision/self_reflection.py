from dataclasses import dataclass


@dataclass(frozen=True)
class Reflection:
    confidence_adjustment: float
    warnings: list[str]


def reflect(*, option_count: int, unknown_count: int, confidence: float) -> Reflection:
    warnings: list[str] = []
    adjustment = 0.0
    if option_count < 2:
        warnings.append("Fewer than two alternatives were evaluated.")
        adjustment -= 0.15
    if unknown_count >= 3:
        warnings.append("Multiple unresolved unknowns reduce confidence.")
        adjustment -= 0.10
    if confidence > 0.9 and unknown_count > 0:
        warnings.append("High confidence with unresolved unknowns requires caution.")
        adjustment -= 0.05
    return Reflection(confidence_adjustment=adjustment, warnings=warnings)
