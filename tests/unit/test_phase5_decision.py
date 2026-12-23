from app.domains.decision.action_selection import choose_action
from app.domains.decision.decision_engine import decide
from app.domains.decision.option_engine import evaluate_option
from app.domains.decision.uncertainty import assess_unknown


def test_multi_objective_option_evaluation():
    result = evaluate_option(
        {
            "id": "A",
            "objectives": {"goal_alignment": 1.0, "family": 0.8},
            "expected_outcome": 0.9,
            "risk": 0.2,
            "reversibility": 0.9,
            "confidence": 0.8,
        },
        {"goal_alignment": 1.0, "family": 1.0},
    )
    assert result.utility > 0.7
    assert any("risk=" in item for item in result.rationale)


def test_value_of_information_positive_when_impact_exceeds_cost():
    result = assess_unknown(
        {
            "description": "Will the permit be approved?",
            "importance": 0.9,
            "impact_if_wrong": 0.9,
            "information_cost": 0.1,
        }
    )
    assert result.value_of_information > 0


def test_wait_is_explicit_action():
    action = choose_action(
        top_utility=0.8,
        key_uncertainty_importance=0.95,
        value_of_information=0.7,
    )
    assert action.action == "wait"
    assert action.reason


def test_gate5_explanation_contains_uncertainty_and_fallback():
    result = decide(
        options=[
            {
                "id": "A",
                "objectives": {"goal_alignment": 0.9},
                "expected_outcome": 0.9,
                "risk": 0.2,
                "reversibility": 0.8,
                "confidence": 0.8,
            },
            {
                "id": "B",
                "objectives": {"goal_alignment": 0.7},
                "expected_outcome": 0.7,
                "risk": 0.1,
                "reversibility": 0.9,
                "confidence": 0.9,
            },
        ],
        unknowns=[
            {
                "description": "availability changes",
                "importance": 0.5,
                "impact_if_wrong": 0.8,
                "information_cost": 0.1,
            }
        ],
        objective_weights={"goal_alignment": 1.0},
    )
    assert result.chosen_option == "A"
    assert result.fallback_option == "B"
    assert "Key uncertainty:" in result.reasoning_summary
    assert "prefer B" in result.reasoning_summary
