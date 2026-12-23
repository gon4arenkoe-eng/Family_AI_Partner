from dataclasses import dataclass

from .action_selection import ActionSelection, choose_action
from .option_engine import OptionEvaluation, evaluate_option
from .self_reflection import reflect
from .uncertainty import UnknownAssessment, key_unknown


@dataclass(frozen=True)
class DecisionResult:
    chosen_option: str
    fallback_option: str
    confidence: float
    reasoning_summary: str
    key_uncertainty: UnknownAssessment
    action_selection: ActionSelection
    evaluations: list[OptionEvaluation]


def decide(
    *,
    options: list[dict],
    unknowns: list[dict],
    objective_weights: dict[str, float],
) -> DecisionResult:
    if len(options) < 2:
        raise ValueError("At least two options are required for a decision.")

    evaluations = sorted(
        [evaluate_option(option, objective_weights) for option in options],
        key=lambda item: item.utility,
        reverse=True,
    )
    top, fallback = evaluations[0], evaluations[1]
    unknown = key_unknown(unknowns)

    base_confidence = min(
        top.confidence,
        max(0.0, 0.5 + max(0.0, top.utility - fallback.utility)),
    )
    reflection = reflect(
        option_count=len(options),
        unknown_count=len(unknowns),
        confidence=base_confidence,
    )
    confidence = max(0.0, min(1.0, base_confidence + reflection.confidence_adjustment))
    action = choose_action(
        top_utility=top.utility,
        key_uncertainty_importance=unknown.importance,
        value_of_information=unknown.value_of_information,
    )

    reasons = ", ".join(top.rationale[:2])
    summary = (
        f"Recommend {top.option_id} because {reasons}. "
        f"Key uncertainty: {unknown.description}. "
        f"If that uncertainty resolves differently, prefer {fallback.option_id}."
    )
    if reflection.warnings:
        summary += " Reflection: " + " ".join(reflection.warnings)

    return DecisionResult(
        chosen_option=top.option_id,
        fallback_option=fallback.option_id,
        confidence=round(confidence, 6),
        reasoning_summary=summary,
        key_uncertainty=unknown,
        action_selection=action,
        evaluations=evaluations,
    )
