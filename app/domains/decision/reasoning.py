from dataclasses import dataclass


@dataclass(frozen=True)
class ReasoningRoute:
    capability: str
    provider_agnostic: bool = True


def route_for_decision(significance: float, uncertainty: float) -> ReasoningRoute:
    if significance >= 0.8 or uncertainty >= 0.8:
        return ReasoningRoute(capability="deep_reasoning")
    return ReasoningRoute(capability="standard_reasoning")
