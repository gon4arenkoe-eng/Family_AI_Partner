def normalize_routing_change(payload: dict) -> dict:
    return {"kind": "routing_policy", **payload}
