"""Phase 13 device command validation and Phase 6 pipeline dispatch."""

import re
import uuid
from urllib.parse import urlparse

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.identity.models import Member, Role

from .adapters.registry import get_adapter
from .models import Device, DeviceCapability

HOME_ASSISTANT_CONTROL_CAPABILITIES = frozenset(
    f"home_assistant.{domain}.control"
    for domain in ("light", "switch", "climate", "cover", "fan", "media_player")
)
COMPUTER_AGENT_CONTROL_CAPABILITIES = frozenset(
    {
        "computer.apps.launch",
        "computer.browser.open",
        "computer.mouse.control",
        "computer.keyboard.control",
        "computer.files.write",
        "computer.shell.run",
    }
)
SUPPORTED_DEVICE_CONTROL_CAPABILITIES = (
    HOME_ASSISTANT_CONTROL_CAPABILITIES | COMPUTER_AGENT_CONTROL_CAPABILITIES
)
_ENTITY_ID = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
_KEY_NAME = re.compile(r"^[a-z0-9_]{1,32}$")


class DeviceCommandError(PermissionError):
    pass


async def validate_device_command(
    db: AsyncSession,
    *,
    actor: Member,
    capability: str,
    payload: dict,
    lock: bool = False,
) -> Device:
    if capability not in SUPPORTED_DEVICE_CONTROL_CAPABILITIES:
        raise DeviceCommandError("This device write capability has no execution adapter.")
    if actor.role != Role.OWNER:
        raise DeviceCommandError("Only the family owner can control a device.")
    try:
        device_id = uuid.UUID(str(payload.get("device_id", "")))
    except (ValueError, TypeError, AttributeError) as exc:
        raise DeviceCommandError("A valid device_id is required.") from exc

    query = select(Device).where(
        Device.id == device_id,
        Device.family_id == actor.family_id,
        Device.owner_id == actor.id,
        Device.adapter_name == ("home_assistant" if capability in HOME_ASSISTANT_CONTROL_CAPABILITIES else "computer_agent"),
    )
    if lock:
        query = query.with_for_update()
    device = await db.scalar(query)
    if device is None:
        raise DeviceCommandError("Device is not registered to this owner.")
    if device.trust_level != "trusted" or device.health_status != "healthy":
        raise DeviceCommandError("Device must be trusted and healthy before control.")

    capability_row = await db.scalar(
        select(DeviceCapability).where(
            DeviceCapability.device_id == device.id,
            DeviceCapability.capability == capability,
        )
    )
    if capability_row is None or capability_row.read_write not in {"write", "both"}:
        raise DeviceCommandError("The device does not have this registered write capability.")
    if capability in HOME_ASSISTANT_CONTROL_CAPABILITIES:
        expected_domain = capability.split(".")[1]
        if device.external_id.split(".", 1)[0] != expected_domain:
            raise DeviceCommandError("Device entity domain does not match its capability.")
    return device


def validate_device_command_input(*, capability: str, command: str, parameters: dict) -> None:
    if not isinstance(parameters, dict):
        raise TypeError("command parameters must be an object")
    if capability in HOME_ASSISTANT_CONTROL_CAPABILITIES:
        from .adapters.home_assistant import HomeAssistantAdapter

        HomeAssistantAdapter._command(capability.split(".")[1], command, parameters)
        return
    if capability == "computer.apps.launch" and command == "launch":
        if set(parameters) - {"target", "args"}:
            raise ValueError("only target and args are accepted")
        target = parameters.get("target")
        args = parameters.get("args", [])
        if not isinstance(target, str) or not target.strip() or len(target) > 512:
            raise ValueError("target must be a non-empty string of at most 512 characters")
        if not isinstance(args, list) or len(args) > 32 or any(
            not isinstance(arg, str) or len(arg) > 256 for arg in args
        ):
            raise ValueError("args must be up to 32 strings of at most 256 characters")
        return
    if capability == "computer.browser.open" and command == "open":
        if set(parameters) != {"url"}:
            raise ValueError("only url is accepted")
        url = parameters.get("url")
        if not isinstance(url, str) or len(url) > 2048:
            raise ValueError("url must be a string of at most 2048 characters")
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError("only credential-free http(s) URLs are allowed")
        return
    if capability == "computer.mouse.control":
        if command == "scroll":
            if set(parameters) != {"scroll"}:
                raise ValueError("scroll requires only the scroll parameter")
            value = parameters["scroll"]
            if isinstance(value, bool) or not isinstance(value, int) or not -1000 <= value <= 1000:
                raise ValueError("scroll must be an integer between -1000 and 1000")
            return
        if command in {"move", "click", "double_click"}:
            expected = {"x", "y"} if command == "move" else {"x", "y", "button"}
            if set(parameters) != expected:
                raise ValueError("mouse command parameters do not match the requested operation")
            for coordinate in ("x", "y"):
                value = parameters[coordinate]
                if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 32767:
                    raise ValueError(f"{coordinate} must be an integer between 0 and 32767")
            if command != "move" and parameters["button"] not in {"left", "right", "middle"}:
                raise ValueError("unsupported mouse button")
            return
    if capability == "computer.keyboard.control":
        if command == "type":
            text = parameters.get("text")
            if set(parameters) != {"text"} or not isinstance(text, str) or len(text) > 5000:
                raise ValueError("type requires text of at most 5000 characters")
            return
        if command == "press":
            keys = parameters.get("keys")
            if (
                set(parameters) != {"keys"}
                or not isinstance(keys, list)
                or not 1 <= len(keys) <= 5
                or any(not isinstance(key, str) or not _KEY_NAME.fullmatch(key) for key in keys)
            ):
                raise ValueError("press requires 1-5 valid key names")
            if {key.lower() for key in keys} >= {"ctrl", "alt", "delete"}:
                raise ValueError("secure attention key sequence is blocked")
            return
    if capability == "computer.files.write" and command == "write":
        if set(parameters) != {"path", "content"}:
            raise ValueError("file write requires only path and content")
        path, content = parameters.get("path"), parameters.get("content")
        if not isinstance(path, str) or not path.strip() or len(path) > 4096:
            raise ValueError("path must be a non-empty string of at most 4096 characters")
        if not isinstance(content, str) or len(content.encode("utf-8")) > 1_000_000:
            raise ValueError("content must be text of at most 1 MB")
        return
    if capability == "computer.shell.run" and command == "run":
        if set(parameters) - {"command", "timeout", "cwd"}:
            raise ValueError("unsupported shell parameters")
        shell_command = parameters.get("command")
        timeout = parameters.get("timeout", 60)
        cwd = parameters.get("cwd")
        if not isinstance(shell_command, str) or not shell_command.strip() or len(shell_command) > 5000:
            raise ValueError("command must be a non-empty string of at most 5000 characters")
        if isinstance(timeout, bool) or not isinstance(timeout, int) or not 1 <= timeout <= 600:
            raise ValueError("timeout must be an integer between 1 and 600 seconds")
        if cwd is not None and (not isinstance(cwd, str) or len(cwd) > 4096):
            raise ValueError("cwd must be a string of at most 4096 characters")
        return
    raise ValueError("command is not supported for this device capability")


async def execute_device_command(
    db: AsyncSession,
    *,
    actor: Member,
    capability: str,
    payload: dict,
    action_id: str,
) -> dict:
    device = await validate_device_command(
        db, actor=actor, capability=capability, payload=payload, lock=True
    )
    try:
        validate_device_command_input(
            capability=capability,
            command=payload.get("command"),
            parameters=payload.get("parameters", {}),
        )
        if device.adapter_name == "home_assistant":
            if not _ENTITY_ID.fullmatch(device.external_id):
                raise DeviceCommandError("Registered Home Assistant entity ID is invalid.")
            adapter = get_adapter(device.adapter_name)
            return await adapter.execute_control(
                entity_id=device.external_id,
                capability=capability,
                command=payload.get("command"),
                parameters=payload.get("parameters", {}),
            )
        adapter = get_adapter(device.adapter_name)
        return await adapter.execute_control(
            device=device,
            capability=capability,
            command=payload.get("command"),
            parameters=payload.get("parameters", {}),
            actor_id=str(actor.id),
            action_id=action_id,
        )
    except (ValueError, TypeError) as exc:
        raise DeviceCommandError(str(exc)) from exc
    except httpx.HTTPError:
        # Do not return URLs, authorization data, or remote response bodies.
        return {
            "operation": capability,
            "technical_success": False,
            "verified": False,
            "error": "device_adapter_unavailable",
        }
