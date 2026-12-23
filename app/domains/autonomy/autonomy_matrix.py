from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from .levels import AutonomyLevel

BLOCKED_DOMAINS = frozenset({"governance", "immutable_core"})

# Canonical defaults from source §13.11.
DEFAULT_LEVELS: dict[str, AutonomyLevel] = {
    "search": AutonomyLevel.CONDITIONAL,
    "task_organization": AutonomyLevel.CONDITIONAL,
    "calendar": AutonomyLevel.CONDITIONAL,
    "reminders": AutonomyLevel.HIGH,
    "purchases": AutonomyLevel.SUPERVISED,
    "communications": AutonomyLevel.ASSISTED,
    "financial_analysis": AutonomyLevel.SUPERVISED,
    "financial_transaction": AutonomyLevel.MANUAL,
    "governance": AutonomyLevel.BLOCKED,
    "immutable_core": AutonomyLevel.BLOCKED,
}


@dataclass(slots=True)
class MatrixEntry:
    domain: str
    current_level: AutonomyLevel
    last_changed_at: datetime
    changed_reason: str


class AutonomyMatrix:
    def __init__(self) -> None:
        now = datetime.now(timezone.utc)
        self._entries = {
            domain: MatrixEntry(domain, level, now, "canonical_default")
            for domain, level in DEFAULT_LEVELS.items()
        }

    def level(self, domain: str) -> AutonomyLevel:
        return self._entries.get(
            domain,
            MatrixEntry(domain, AutonomyLevel.MANUAL, datetime.now(timezone.utc), "default_deny"),
        ).current_level

    def entries(self) -> tuple[MatrixEntry, ...]:
        return tuple(self._entries.values())

    def set_level(self, domain: str, level: AutonomyLevel, *, reason: str, validated: bool) -> None:
        if domain in BLOCKED_DOMAINS and level != AutonomyLevel.BLOCKED:
            raise PermissionError(f"{domain} is immutable BLOCKED")
        current = self.level(domain)
        if level > current and not validated:
            raise PermissionError("autonomy escalation requires validated evidence")
        self._entries[domain] = MatrixEntry(
            domain=domain,
            current_level=level,
            last_changed_at=datetime.now(timezone.utc),
            changed_reason=reason,
        )
