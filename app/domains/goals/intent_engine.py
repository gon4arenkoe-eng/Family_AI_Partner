from dataclasses import dataclass


@dataclass(frozen=True)
class Intent:
    desired_outcome: str
    constraints: list[str]
    success_signal: str


def normalize_intent(
    desired_outcome: str,
    *,
    constraints: list[str] | None = None,
    success_signal: str = "",
) -> Intent:
    return Intent(
        desired_outcome=desired_outcome.strip(),
        constraints=constraints or [],
        success_signal=success_signal.strip(),
    )
