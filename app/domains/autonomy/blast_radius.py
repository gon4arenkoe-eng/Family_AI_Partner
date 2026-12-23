from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BlastRadius:
    objects_affected: int = 1
    monetary_value: float = 0.0
    irreversible: bool = False
    external_recipients: int = 0

    @property
    def score(self) -> float:
        object_factor = min(self.objects_affected / 100.0, 1.0)
        money_factor = min(self.monetary_value / 5000.0, 1.0)
        recipient_factor = min(self.external_recipients / 20.0, 1.0)
        irreversible_factor = 1.0 if self.irreversible else 0.0
        return max(object_factor, money_factor, recipient_factor, irreversible_factor)


def requires_confirmation(radius: BlastRadius, threshold: float = 0.70) -> bool:
    return radius.score >= threshold
