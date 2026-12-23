from pathlib import Path

REQUIRED = [
    "MASTER_PLAN.md",
    "docs/architecture/DOMAIN_BOUNDARIES.md",
    "docs/architecture/GOVERNANCE_BOUNDARY.md",
    "docs/architecture/IMMUTABLE_CORE.md",
    "docs/architecture/DB_SCHEMA_V0.sql",
    "docs/architecture/TEST_STRATEGY_V0.md",
    "docs/architecture/VERSION_REGISTRY.md",
    "docs/adr/ADR-0001-authentication.md",
    "docs/sequence/phase0_sequences.md",
    "docs/api/openapi.json",
    "app/contracts/domain/models.py",
    "app/contracts/events/event_envelope_v1.schema.json",
    "app/contracts/events/REGISTRY.md",
]


def test_required_phase0_artifacts_exist():
    missing = [
        path
        for path in REQUIRED
        if not Path(path).exists()
    ]

    assert not missing, f"Missing Phase 0 artifacts: {missing}"
