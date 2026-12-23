from urllib.parse import urlparse

import httpx

from app.core.config.settings import get_settings
from app.core.security.device_signing import canonical_json_bytes, signed_device_headers


class ComputerAgentAdapter:
    """Read-only discovery and health adapter for a paired local device agent."""

    name = "computer_agent"

    def __init__(self, base_url: str, token: str):
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError("Device agent URL must be an http(s) origin without embedded credentials")
        if not token:
            raise ValueError("Device agent token is required")
        self.base_url = base_url.rstrip("/")
        self.token = token

    async def _system(self) -> dict:
        async with httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=httpx.Timeout(8.0, connect=3.0),
        ) as client:
            response = await client.get("/v1/system")
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise TypeError("Computer agent returned an invalid system response")
            return data

    async def execute_control(
        self,
        *,
        device,
        capability: str,
        command: str,
        parameters: dict,
        actor_id: str,
        action_id: str,
    ) -> dict:
        routes = {
            ("computer.apps.launch", "launch"): ("/v1/apps/launch", "launched"),
            ("computer.browser.open", "open"): ("/v1/browser/open", None),
            ("computer.mouse.control", "move"): ("/v1/mouse", "done"),
            ("computer.mouse.control", "click"): ("/v1/mouse", "done"),
            ("computer.mouse.control", "double_click"): ("/v1/mouse", "done"),
            ("computer.mouse.control", "scroll"): ("/v1/mouse", "done"),
            ("computer.keyboard.control", "type"): ("/v1/keyboard", "done"),
            ("computer.keyboard.control", "press"): ("/v1/keyboard", "done"),
            ("computer.files.write", "write"): ("/v1/files/write", "written"),
            ("computer.shell.run", "run"): ("/v1/shell", None),
        }
        route = routes.get((capability, command))
        if route is None:
            raise ValueError("command is not supported by the Computer Agent")
        path, expected_status = route
        if capability == "computer.apps.launch":
            body = {"target": parameters["target"], "args": parameters.get("args", [])}
        elif capability == "computer.browser.open":
            body = {"url": parameters["url"]}
        elif capability == "computer.mouse.control":
            body = {
                "action": command,
                "x": parameters.get("x"),
                "y": parameters.get("y"),
                "button": parameters.get("button", "left"),
                "scroll": parameters.get("scroll", 0),
            }
        elif command == "type":
            body = {"text": parameters["text"]}
        elif command == "press":
            body = {"keys": parameters["keys"]}
        elif capability == "computer.files.write":
            body = {"path": parameters["path"], "content": parameters["content"]}
        else:
            body = {
                "command": parameters["command"],
                "timeout": parameters.get("timeout", 60),
                "cwd": parameters.get("cwd"),
            }
        body_bytes = canonical_json_bytes(body)
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json; charset=utf-8",
        }
        headers.update(
            signed_device_headers(
                get_settings().device_signing_secret,
                method="POST",
                path=path,
                actor_id=actor_id,
                action_id=action_id,
                body=body_bytes,
            )
        )
        async with httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=httpx.Timeout(15.0, connect=3.0),
        ) as client:
            response = await client.post(path, content=body_bytes)
            response.raise_for_status()
            result = response.json()
        if not isinstance(result, dict):
            raise TypeError("Computer Agent returned an invalid command response")
        if capability == "computer.browser.open":
            verified = bool(result.get("opened"))
        elif capability == "computer.shell.run":
            verified = result.get("returncode") == 0
        else:
            verified = result.get("status") == expected_status
        return {
            "operation": capability,
            "command": command,
            "device_id": str(device.id),
            "technical_success": True,
            "verified": verified,
            "agent_result": result,
        }

    async def health_check(self) -> dict:
        try:
            data = await self._system()
        except (httpx.HTTPError, ValueError, TypeError):
            return {"status": "offline"}
        return {"status": "healthy", "platform": data.get("platform"), "machine": data.get("machine")}

    async def health_snapshot(self) -> dict[str, str]:
        try:
            data = await self._system()
        except (httpx.HTTPError, ValueError, TypeError):
            return {}
        external_id = f"{data.get('hostname', 'computer')}:{data.get('user', 'user')}"
        return {external_id: "healthy"}

    async def discover(self) -> list[dict]:
        data = await self._system()
        return [
            {
                "external_id": f"{data.get('hostname', 'computer')}:{data.get('user', 'user')}",
                "name": str(data.get("hostname") or "Local computer")[:200],
                "device_type": "computer",
                "adapter_name": self.name,
                "metadata": {
                    "platform": data.get("platform"),
                    "platform_release": data.get("platform_release"),
                    "machine": data.get("machine"),
                    "control_mode": data.get("control_mode"),
                },
                "capabilities": [
                    {"capability": "computer.system.read", "read_write": "read", "risk_category": "low"},
                    {"capability": "computer.files.read", "read_write": "read", "risk_category": "medium"},
                ] + (
                    [
                        {"capability": "computer.apps.launch", "read_write": "write", "risk_category": "high"},
                        {"capability": "computer.browser.open", "read_write": "write", "risk_category": "high"},
                        {"capability": "computer.mouse.control", "read_write": "write", "risk_category": "high"},
                        {"capability": "computer.keyboard.control", "read_write": "write", "risk_category": "high"},
                        {"capability": "computer.files.write", "read_write": "write", "risk_category": "critical"},
                        {"capability": "computer.shell.run", "read_write": "write", "risk_category": "critical"},
                    ]
                    if data.get("control_mode") == "full"
                    else []
                ),
            }
        ]
