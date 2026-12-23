def normalize_memory_change(payload: dict) -> dict:
    return {"kind": "memory_strategy", **payload}
