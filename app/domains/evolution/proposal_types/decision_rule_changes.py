def normalize_decision_rule_change(payload: dict) -> dict:
    return {"kind": "decision_rule", **payload}
