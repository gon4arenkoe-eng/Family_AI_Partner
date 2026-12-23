import hashlib
import math
from typing import Protocol

DIMENSIONS = 64


class EmbeddingProvider(Protocol):
    def embed(self, text: str) -> list[float]: ...


class DeterministicEmbeddingProvider:
    """Offline dev/test provider behind an abstract provider interface."""

    def embed(self, text: str) -> list[float]:
        raw = hashlib.sha512(text.encode("utf-8")).digest()
        values = [((b / 255.0) * 2.0) - 1.0 for b in raw[:DIMENSIONS]]
        norm = math.sqrt(sum(v * v for v in values)) or 1.0
        return [v / norm for v in values]


provider: EmbeddingProvider = DeterministicEmbeddingProvider()
