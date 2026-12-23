from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class AutonomyBudget:
    domain: str
    max_actions: int
    used_actions: int = 0

    def consume(self) -> None:
        if self.used_actions >= self.max_actions:
            raise PermissionError(f"autonomy budget exhausted for {self.domain}")
        self.used_actions += 1
