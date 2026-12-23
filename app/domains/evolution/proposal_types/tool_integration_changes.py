def normalize_tool_integration_change(payload: dict) -> dict:
    return {"kind": "tool_integration", **payload}
