from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReliabilityProfile:
    success_count: int
    failure_count: int
    override_count: int
    critical_failure_count: int = 0

    @property
    def total(self) -> int:
        return self.success_count + self.failure_count

    @property
    def success_rate(self) -> float:
        return self.success_count / self.total if self.total else 0.0


@dataclass(frozen=True, slots=True)
class AutonomyScore:
    reliability: float
    evidence: int
    override_rate: float
    critical_failures: int
    score: float


def compute_score(profile: ReliabilityProfile) -> AutonomyScore:
    total_signals = max(profile.total + profile.override_count, 1)
    override_rate = profile.override_count / total_signals
    penalty = min(0.50, override_rate * 0.5 + profile.critical_failure_count * 0.25)
    score = max(0.0, min(1.0, profile.success_rate - penalty))
    return AutonomyScore(
        reliability=profile.success_rate,
        evidence=profile.total,
        override_rate=override_rate,
        critical_failures=profile.critical_failure_count,
        score=score,
    )
