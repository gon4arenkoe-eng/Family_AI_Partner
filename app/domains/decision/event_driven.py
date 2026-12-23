PRIORITY_ORDER = {
    "background": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}

INTERRUPTION_POLICY = {
    "background": "do_not_disturb",
    "low": "background",
    "medium": "normal",
    "high": "important",
    "critical": "urgent",
}


def interruption_mode(priority: str) -> str:
    return INTERRUPTION_POLICY.get(priority, "background")
