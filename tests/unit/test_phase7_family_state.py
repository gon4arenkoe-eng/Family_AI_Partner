import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.domains.family_state.engine import ALLOWED_SIGNAL_SOURCES, normalized_pair, summarize_load


def test_relationship_pair_is_canonical():
    a = uuid.UUID("22222222-2222-2222-2222-222222222222")
    b = uuid.UUID("11111111-1111-1111-1111-111111111111")
    assert normalized_pair(a, b) == (b, a)
    assert normalized_pair(b, a) == (b, a)


def test_relationship_cannot_target_same_member():
    member = uuid.uuid4()
    with pytest.raises(ValueError):
        normalized_pair(member, member)


def test_load_summary_is_confidence_weighted_and_ignores_expired():
    now = datetime.now(timezone.utc)
    signals = [
        SimpleNamespace(value=0.8, confidence=1.0, expires_at=None),
        SimpleNamespace(value=0.2, confidence=0.5, expires_at=None),
        SimpleNamespace(value=1.0, confidence=1.0, expires_at=now - timedelta(seconds=1)),
    ]
    result = summarize_load(signals, now=now)
    assert result.signal_count == 2
    assert result.score == 0.6
    assert result.confidence == 0.75


def test_no_mind_reading_sources_are_closed_set():
    assert ALLOWED_SIGNAL_SOURCES == {"explicit", "observable", "historical_pattern"}
    assert "inferred_emotion" not in ALLOWED_SIGNAL_SOURCES
    assert "mind_reading" not in ALLOWED_SIGNAL_SOURCES
