def build_dry_run(*, tool_name: str, capability: str, payload: dict) -> dict:
    return {
        "executed": False,
        "tool": tool_name,
        "capability": capability,
        "predicted_effect": {
            "operation": capability,
            "payload": payload,
        },
        "side_effects": [],
    }
