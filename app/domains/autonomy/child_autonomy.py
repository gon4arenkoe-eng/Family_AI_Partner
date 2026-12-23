from __future__ import annotations

from dataclasses import dataclass

from .levels import AutonomyLevel

DEFAULT_CHILD_MAX = AutonomyLevel.SUPERVISED
DEFAULT_TEEN_MAX = AutonomyLevel.CONDITIONAL


@dataclass(frozen=True, slots=True)
class ChildAutonomyProfile:
    member_id: str
    role: str
    domain: str
    max_level: AutonomyLevel
    requires_parent_confirmation: bool = True


def cap_for_role(role: str) -> AutonomyLevel | None:
    normalized = role.lower()
    if normalized == "child":
        return DEFAULT_CHILD_MAX
    if normalized == "teen":
        return DEFAULT_TEEN_MAX
    return None
