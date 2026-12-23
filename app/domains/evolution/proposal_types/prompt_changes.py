def normalize_prompt_change(payload: dict) -> dict:
    return {"kind": "prompt", **payload}
