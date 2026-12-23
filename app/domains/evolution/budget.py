from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class EvolutionBudget:
    period: str
    max_concurrent_candidates: int
    used: int = 0

    def reserve(self) -> None:
        if self.used >= self.max_concurrent_candidates:
            raise RuntimeError("evolution budget exhausted")
        self.used += 1

    def release(self) -> None:
        self.used = max(0, self.used - 1)


def priority_score(
    *,
    expected_utility: float,
    confidence: float,
    risk: float,
    implementation_cost: float,
) -> float:
    return (
        0.40 * expected_utility
        + 0.25 * confidence
        - 0.20 * risk
        - 0.15 * implementation_cost
    )
