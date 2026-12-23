from __future__ import annotations

from dataclasses import dataclass

from .autonomy_matrix import AutonomyMatrix
from .autonomy_score import ReliabilityProfile, compute_score
from .levels import AutonomyLevel


@dataclass(frozen=True, slots=True)
class EscalationEvidence:
    measured: bool
    learned: bool
    validated: bool
    validator_ref: str | None


def try_escalate(
    matrix: AutonomyMatrix,
    domain: str,
    profile: ReliabilityProfile,
    evidence: EscalationEvidence,
) -> bool:
    current = matrix.level(domain)
    score = compute_score(profile)
    if current >= AutonomyLevel.HIGH:
        return False
    if not (evidence.measured and evidence.learned and evidence.validated and evidence.validator_ref):
        return False

    if current == AutonomyLevel.SUPERVISED:
        eligible = (
            score.evidence >= 100
            and score.reliability >= 0.98
            and score.critical_failures == 0
            and score.override_rate <= 0.05
        )
    elif current == AutonomyLevel.CONDITIONAL:
        eligible = (
            score.evidence >= 500
            and score.reliability >= 0.996
            and score.critical_failures == 0
            and score.override_rate <= 0.02
        )
    else:
        eligible = score.evidence >= 100 and score.reliability >= 0.98 and score.critical_failures == 0

    if not eligible:
        return False

    matrix.set_level(
        domain,
        AutonomyLevel(current + 1),
        reason=f"validated_reliability:{evidence.validator_ref}",
        validated=True,
    )
    return True


def apply_decay(
    matrix: AutonomyMatrix,
    domain: str,
    *,
    severity: str,
    critical: bool = False,
) -> AutonomyLevel:
    current = matrix.level(domain)
    if current == AutonomyLevel.BLOCKED:
        return current

    if critical:
        target = AutonomyLevel.MANUAL
    elif severity.lower() in {"high", "critical"}:
        target = max(AutonomyLevel.MANUAL, AutonomyLevel(current - 2))
    else:
        target = max(AutonomyLevel.MANUAL, AutonomyLevel(current - 1))

    matrix.set_level(
        domain,
        target,
        reason=f"incident_decay:{severity}",
        validated=False,
    )
    return target
