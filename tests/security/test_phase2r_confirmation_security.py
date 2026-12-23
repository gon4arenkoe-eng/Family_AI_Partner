import uuid
from types import SimpleNamespace

from app.domains.governance.confirmation import action_digest


def _action(payload):
    return SimpleNamespace(
        id=uuid.UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
        owner_id=uuid.UUID("11111111-1111-1111-1111-111111111111"),
        capability="computer.shell.run",
        category="device_control",
        domain="device",
        payload_json=payload,
    )


def test_confirmation_digest_is_stable_for_same_action():
    left = action_digest(_action({"command": "run", "parameters": {"command": "Get-Date"}}))
    right = action_digest(_action({"parameters": {"command": "Get-Date"}, "command": "run"}))
    assert left == right
    assert len(left) == 64


def test_confirmation_digest_changes_if_action_payload_changes():
    approved = action_digest(_action({"command": "run", "parameters": {"command": "Get-Date"}}))
    changed = action_digest(_action({"command": "run", "parameters": {"command": "Remove-Item x"}}))
    assert approved != changed
