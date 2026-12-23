ALLOWED_NEXT = {
    "approved": {"shadow"},
    "shadow": {"canary"},
    "canary": {"parallel", "production"},
    "parallel": {"production"},
    "production": set(),
}


def can_promote(current: str, target: str, *, incident_count: int, validation_passed: bool) -> bool:
    if not validation_passed or incident_count > 0:
        return False
    return target in ALLOWED_NEXT.get(current, set())


def rollout_fraction(mode: str) -> float:
    return {"shadow": 0.0, "canary": 0.1, "parallel": 0.5, "production": 1.0}[mode]
