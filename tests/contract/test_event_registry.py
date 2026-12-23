import json
from pathlib import Path

from jsonschema import Draft202012Validator


def test_event_envelope_schema_is_valid():
    path = Path("app/contracts/events/event_envelope_v1.schema.json")
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)


def test_registry_contains_required_events():
    text = Path("app/contracts/events/REGISTRY.md").read_text(encoding="utf-8")
    required = [
        "action.requested.v1",
        "action.executed.v1",
        "action.failed.v1",
        "decision.made.v1",
        "memory.written.v1",
        "policy.violation.v1",
        "risk.assessed.v1",
        "consent.changed.v1",
        "emergency_stop.changed.v1",
        "system.version.changed.v1",
    ]
    for event in required:
        assert event in text
