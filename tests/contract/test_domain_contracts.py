from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.contracts.domain.models import GovernanceDecision, MemoryObject


def test_memory_object_requires_provenance_and_owner():
    item = MemoryObject(
        id=uuid4(),
        type="fact",
        owner_id=uuid4(),
        privacy_domain="PRIVATE",
        content={"value": "example"},
        knowledge_type="fact",
        source="user",
        provenance={"source": "user"},
        confidence=0.9,
        created_at=datetime.now(timezone.utc),
        status="active",
        version=1,
        retention_policy="no_ttl",
        sensitivity="P2",
    )

    assert item.owner_id is not None
    assert item.provenance


def test_memory_confidence_bounds():
    with pytest.raises(ValidationError):
        MemoryObject(
            id=uuid4(),
            type="fact",
            owner_id=uuid4(),
            privacy_domain="PRIVATE",
            knowledge_type="fact",
            source="user",
            provenance={"source": "user"},
            confidence=1.5,
            created_at=datetime.now(timezone.utc),
            status="active",
            version=1,
            retention_policy="no_ttl",
            sensitivity="P2",
        )


def test_governance_decision_is_immutable():
    decision = GovernanceDecision(
        id=uuid4(),
        action_ref="action:test",
        actor_id=uuid4(),
        decision="deny",
        risk_ref=uuid4(),
        reason_codes=["DEFAULT_DENY"],
        created_at=datetime.now(timezone.utc),
    )

    with pytest.raises(ValidationError):
        decision.decision = "allow"
