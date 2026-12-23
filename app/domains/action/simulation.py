def simulate(*, capability: str, payload: dict, reversible: bool, risk_category: str) -> dict:
    return {
        "capability": capability,
        "expected_state_change": payload,
        "risk_category": risk_category,
        "reversible": reversible,
        "estimated_success_probability": 0.95 if risk_category == "general" else 0.80,
    }
