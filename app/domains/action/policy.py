BLOCKED_CATEGORIES = frozenset(
    {
        "financial",
        "destructive",
        "governance_change",
        "critical_infrastructure",
    }
)

ALLOWED_AUTONOMOUS_CAPABILITIES = frozenset(
    {
        "task.create",
        "information.organize",
        "reminder.create",
        "calendar.update",
        "document.prepare",
        "research.search",
        "monitor.check",
        "notification.create",
    }
)


def category_allowed(category: str) -> bool:
    return category not in BLOCKED_CATEGORIES


def autonomous_capability_allowed(capability: str) -> bool:
    return capability in ALLOWED_AUTONOMOUS_CAPABILITIES
