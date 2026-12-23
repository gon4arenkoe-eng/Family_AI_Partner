from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .levels import AutonomyLevel


class AutonomyEffect(StrEnum):
    BLOCK = "block"
    ASK = "ask"
    CONFIRM = "confirm"
    NOTIFY = "notify"
    AUTONOMOUS = "autonomous"


@dataclass(frozen=True, slots=True)
class AutonomyDecision:
    domain: str
    action_ref: str
    level: AutonomyLevel
    effect: AutonomyEffect
    confirmation_required: bool
    confirmation_strength: str
    reason: str
    score: float
    blast_radius_score: float
