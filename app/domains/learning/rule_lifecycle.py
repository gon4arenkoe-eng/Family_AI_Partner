VALID_TRANSITIONS = {
    "experimental": {"validated"},
    "validated": {"active"},
    "active": {"deprecated"},
    "deprecated": set(),
}


def validate_transition(current: str, target: str) -> None:
    if target not in VALID_TRANSITIONS.get(current, set()):
        raise ValueError(f"Invalid rule transition: {current} -> {target}")
