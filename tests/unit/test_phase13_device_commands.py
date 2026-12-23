import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.domains.identity.models import Role
from app.domains.perception.adapters.computer_agent import ComputerAgentAdapter
from app.domains.perception.adapters.home_assistant import HomeAssistantAdapter
from app.domains.perception.device_commands import (
    DeviceCommandError,
    validate_device_command,
    validate_device_command_input,
)


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeHAClient:
    def __init__(self):
        self.requests = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def post(self, path, *, json):
        self.requests.append(("POST", path, json))
        return FakeResponse([])

    async def get(self, path):
        self.requests.append(("GET", path, None))
        return FakeResponse({"entity_id": "light.desk", "state": "on", "attributes": {}})


@pytest.mark.parametrize(
    ("domain", "command", "parameters", "service", "service_data"),
    [
        ("light", "turn_on", {}, "turn_on", {}),
        ("cover", "set_position", {"position": 35}, "set_cover_position", {"position": 35}),
        ("climate", "set_temperature", {"temperature": 21.5}, "set_temperature", {"temperature": 21.5}),
        ("media_player", "set_volume", {"volume_level": 0.4}, "volume_set", {"volume_level": 0.4}),
    ],
)
def test_home_assistant_commands_map_to_fixed_services(
    domain, command, parameters, service, service_data
):
    assert HomeAssistantAdapter._command(domain, command, parameters)[:2] == (
        service,
        service_data,
    )


@pytest.mark.parametrize(
    ("domain", "command", "parameters"),
    [
        ("light", "toggle", {}),
        ("switch", "turn_on", {"entity_id": "switch.other"}),
        ("cover", "set_position", {"position": 101}),
        ("climate", "set_temperature", {"temperature": 22, "extra": True}),
        ("climate", "set_hvac_mode", {"hvac_mode": "heat", "extra": True}),
        ("media_player", "set_volume", {"volume_level": -0.1}),
    ],
)
def test_home_assistant_rejects_unsafe_or_invalid_commands(domain, command, parameters):
    with pytest.raises(ValueError):
        HomeAssistantAdapter._command(domain, command, parameters)


@pytest.mark.parametrize(
    ("capability", "command", "parameters"),
    [
        ("computer.apps.launch", "launch", {"target": "notepad.exe", "args": []}),
        ("computer.browser.open", "open", {"url": "https://example.com"}),
        ("computer.mouse.control", "click", {"x": 15, "y": 25, "button": "left"}),
        ("computer.keyboard.control", "type", {"text": "hello"}),
        ("computer.files.write", "write", {"path": "C:/temp/a.txt", "content": "ok"}),
        ("computer.shell.run", "run", {"command": "Get-Date", "timeout": 30}),
    ],
)
def test_computer_agent_command_inputs_accept_bounded_supported_shapes(capability, command, parameters):
    validate_device_command_input(capability=capability, command=command, parameters=parameters)


@pytest.mark.parametrize(
    ("capability", "command", "parameters"),
    [
        ("computer.browser.open", "open", {"url": "file:///C:/secret.txt"}),
        ("computer.mouse.control", "click", {"x": -1, "y": 0, "button": "left"}),
        ("computer.keyboard.control", "press", {"keys": ["ctrl", "alt", "delete"]}),
        ("computer.files.write", "write", {"path": "x", "content": "x", "approved": True}),
        ("computer.shell.run", "run", {"command": "Get-Date", "timeout": 9999}),
    ],
)
def test_computer_agent_command_inputs_reject_unsafe_shapes(capability, command, parameters):
    with pytest.raises(ValueError):
        validate_device_command_input(capability=capability, command=command, parameters=parameters)


@pytest.mark.asyncio
async def test_computer_agent_dispatch_is_signed_and_has_no_client_approval(monkeypatch):
    requests = []

    class FakeAgentClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, path, *, content):
            requests.append((path, content))
            return FakeResponse({"target": "notepad.exe", "status": "launched"})

    def fake_client(**kwargs):
        requests.append(("headers", kwargs["headers"]))
        return FakeAgentClient()

    monkeypatch.setattr(
        "app.domains.perception.adapters.computer_agent.httpx.AsyncClient",
        fake_client,
    )
    monkeypatch.setattr(
        "app.domains.perception.adapters.computer_agent.get_settings",
        lambda: SimpleNamespace(device_signing_secret="s" * 48),
    )
    adapter = ComputerAgentAdapter("http://127.0.0.1:8765", "test-token")
    result = await adapter.execute_control(
        device=SimpleNamespace(id=uuid.uuid4()),
        capability="computer.apps.launch",
        command="launch",
        parameters={"target": "notepad.exe", "args": []},
        actor_id="actor-id",
        action_id="action-id",
    )

    headers = requests[0][1]
    assert headers["X-FamAI-Actor-ID"] == "actor-id"
    assert headers["X-FamAI-Action-ID"] == "action-id"
    assert headers["X-FamAI-Signature"]
    payload = requests[1][1].decode("utf-8")
    assert requests[1][0] == "/v1/apps/launch"
    assert '"target":"notepad.exe"' in payload
    assert '"approved"' not in payload
    assert result["technical_success"] is True
    assert result["verified"] is True


@pytest.mark.asyncio
async def test_home_assistant_dispatches_fixed_entity_and_verifies_state(monkeypatch):
    adapter = HomeAssistantAdapter("http://ha.local", "test-token")
    fake_client = FakeHAClient()
    monkeypatch.setattr(adapter, "_client", lambda: fake_client)

    result = await adapter.execute_control(
        entity_id="light.desk",
        capability="home_assistant.light.control",
        command="turn_on",
        parameters={},
    )

    assert fake_client.requests == [
        ("POST", "/api/services/light/turn_on", {"entity_id": "light.desk"}),
        ("GET", "/api/states/light.desk", None),
    ]
    assert result["technical_success"] is True
    assert result["verified"] is True


@pytest.mark.asyncio
async def test_device_command_requires_owner_and_registered_trusted_write_capability():
    actor = SimpleNamespace(
        id=uuid.uuid4(), family_id=uuid.uuid4(), role=Role.OWNER
    )
    device = SimpleNamespace(
        id=uuid.uuid4(),
        family_id=actor.family_id,
        owner_id=actor.id,
        adapter_name="home_assistant",
        external_id="light.desk",
        trust_level="trusted",
        health_status="healthy",
    )
    cap = SimpleNamespace(read_write="write")
    db = SimpleNamespace(scalar=AsyncMock(side_effect=[device, cap]))

    result = await validate_device_command(
        db,
        actor=actor,
        capability="home_assistant.light.control",
        payload={"device_id": str(device.id)},
    )

    assert result is device
    assert db.scalar.await_count == 2


@pytest.mark.asyncio
async def test_device_command_rejects_untrusted_device_before_capability_lookup():
    actor = SimpleNamespace(
        id=uuid.uuid4(), family_id=uuid.uuid4(), role=Role.OWNER
    )
    device = SimpleNamespace(
        id=uuid.uuid4(),
        family_id=actor.family_id,
        owner_id=actor.id,
        adapter_name="home_assistant",
        external_id="light.desk",
        trust_level="untrusted",
        health_status="healthy",
    )
    db = SimpleNamespace(scalar=AsyncMock(return_value=device))

    with pytest.raises(DeviceCommandError, match="trusted and healthy"):
        await validate_device_command(
            db,
            actor=actor,
            capability="home_assistant.light.control",
            payload={"device_id": str(device.id)},
        )
    assert db.scalar.await_count == 1


@pytest.mark.asyncio
async def test_child_cannot_control_any_device_capability():
    actor = SimpleNamespace(
        id=uuid.uuid4(),
        family_id=uuid.uuid4(),
        role=Role.CHILD,
    )
    db = SimpleNamespace(scalar=AsyncMock())

    with pytest.raises(DeviceCommandError, match="Only the family owner"):
        await validate_device_command(
            db,
            actor=actor,
            capability="computer.shell.run",
            payload={"device_id": str(uuid.uuid4())},
        )
    assert db.scalar.await_count == 0
