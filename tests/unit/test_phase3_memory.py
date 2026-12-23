from types import SimpleNamespace

import pytest

from app.domains.memory.contradiction import values_conflict
from app.domains.memory.embeddings import DIMENSIONS, DeterministicEmbeddingProvider
from app.domains.memory.provenance import validate_provenance
from app.domains.memory.ranking import rank


def test_embeddings_are_deterministic_and_fixed_size():
    provider = DeterministicEmbeddingProvider()
    assert provider.embed("same") == provider.embed("same")
    assert len(provider.embed("same")) == DIMENSIONS


def test_provenance_requires_all_invariant_fields():
    with pytest.raises(ValueError):
        validate_provenance({"source": "x"})


def test_contradiction_requires_same_subject_and_different_value():
    assert values_conflict(
        {"subject": "home.city", "value": "A"},
        {"subject": "home.city", "value": "B"},
    )
    assert not values_conflict(
        {"subject": "home.city", "value": "A"},
        {"subject": "home.city", "value": "A"},
    )


def test_ranking_rewards_importance_and_confidence():
    from datetime import datetime, timezone

    low = SimpleNamespace(
        importance=0.1,
        confidence=0.1,
        created_at=datetime.now(timezone.utc),
    )
    high = SimpleNamespace(
        importance=1.0,
        confidence=1.0,
        created_at=datetime.now(timezone.utc),
    )
    assert rank(high, 0.5) > rank(low, 0.5)
