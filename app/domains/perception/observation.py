from dataclasses import dataclass


@dataclass(frozen=True)
class Observation:
    source: str
    modality: str
    payload: dict
    confidence: float
