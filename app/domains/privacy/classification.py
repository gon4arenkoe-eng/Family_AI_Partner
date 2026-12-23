from dataclasses import dataclass
from enum import StrEnum


class PrivacyStage(StrEnum):
    OBSERVABLE = "observable"
    STORABLE = "storable"
    RECALLABLE = "recallable"
    SHARABLE = "sharable"
    ACTIONABLE = "actionable"


@dataclass(frozen=True)
class ClassificationDecision:
    stage: PrivacyStage
    allowed: bool
    reason: str


def classify_pipeline(explicit_grants: set[PrivacyStage] | None = None) -> list[ClassificationDecision]:
    grants = explicit_grants or set()
    decisions: list[ClassificationDecision] = []
    blocked = False
    for stage in PrivacyStage:
        allowed = (stage in grants) and not blocked
        reason = "explicit_grant" if allowed else "default_deny"
        decisions.append(ClassificationDecision(stage=stage, allowed=allowed, reason=reason))
        if not allowed:
            blocked = True
    return decisions
