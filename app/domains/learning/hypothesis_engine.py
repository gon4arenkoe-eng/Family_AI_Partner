from app.domains.learning.metrics import value_of_information


def structure_hypothesis(
    *,
    description: str,
    mechanism: str,
    predicted_effect: dict,
    scope: dict,
    uncertainty: float,
    impact: float,
    information_cost: float,
) -> dict:
    if not description.strip() or not mechanism.strip() or not predicted_effect:
        raise ValueError("Hypothesis requires description, mechanism and predicted effect")
    return {
        "description": description.strip(),
        "mechanism": mechanism.strip(),
        "predicted_effect": predicted_effect,
        "scope": scope,
        "uncertainty": uncertainty,
        "value_of_information": value_of_information(
            uncertainty=uncertainty,
            impact=impact,
            information_cost=information_cost,
        ),
    }
