from dataclasses import dataclass
from datetime import datetime, timezone

from .models import MemoryObject


@dataclass(frozen=True)
class RankedMemory:
    memory: MemoryObject
    score: float


def rank(memory: MemoryObject, semantic_score: float) -> float:
    now = datetime.now(timezone.utc)
    created = memory.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    age_days = max((now - created).total_seconds() / 86400.0, 0.0)
    recency = 1.0 / (1.0 + age_days / 30.0)
    return (
        semantic_score * 0.45
        + memory.importance * 0.30
        + memory.confidence * 0.20
        + recency * 0.05
    )
