from dataclasses import dataclass


@dataclass(frozen=True)
class UnknownAssessment:
    description: str
    importance: float
    value_of_information: float


def assess_unknown(unknown: dict) -> UnknownAssessment:
    importance = float(unknown.get("importance", 0.5))
    impact_if_wrong = float(unknown.get("impact_if_wrong", importance))
    information_cost = float(unknown.get("information_cost", 0.0))
    voi = max(0.0, impact_if_wrong * importance - information_cost)
    return UnknownAssessment(
        description=str(unknown["description"]),
        importance=importance,
        value_of_information=round(voi, 6),
    )


def key_unknown(unknowns: list[dict]) -> UnknownAssessment:
    if not unknowns:
        return UnknownAssessment("No material unknown recorded", 0.0, 0.0)
    assessed = [assess_unknown(item) for item in unknowns]
    return max(assessed, key=lambda item: (item.importance, item.value_of_information))
