import asyncio
from urllib.parse import urlparse

import httpx


class HomeAssistantAdapter:
    """Home Assistant REST discovery; credentials stay in the local deployment."""

    name = "home_assistant"

    def __init__(self, base_url: str, token: str):
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError("Home Assistant URL must be an http(s) origin without embedded credentials")
        if not token:
            raise ValueError("Home Assistant token is required")
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _client(self):
        return httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"},
            timeout=httpx.Timeout(8.0, connect=3.0),
        )

    @staticmethod
    def _matches_postcondition(
        *, domain: str, command: str, expected_state: str | None, state: dict, service_data: dict
    ) -> bool:
        actual_state = state.get("state")
        attributes = state.get("attributes")
        if not isinstance(attributes, dict):
            attributes = {}
        if expected_state is not None:
            return actual_state == expected_state
        if command == "set_temperature":
            actual = attributes.get("temperature")
            return isinstance(actual, (int, float)) and abs(actual - service_data["temperature"]) < 0.1
        if command == "set_position":
            actual = attributes.get("current_position")
            return isinstance(actual, (int, float)) and abs(actual - service_data["position"]) <= 2
        if command == "set_percentage":
            actual = attributes.get("percentage")
            return isinstance(actual, (int, float)) and abs(actual - service_data["percentage"]) <= 2
        if command == "set_volume":
            actual = attributes.get("volume_level")
            return isinstance(actual, (int, float)) and abs(actual - service_data["volume_level"]) < 0.02
        if command == "turn_on":  # Climate/media players may report a mode instead of "on".
            return actual_state not in {"off", "unavailable", "unknown"}
        if domain == "cover" and command == "stop":
            return actual_state not in {"opening", "closing", "unavailable", "unknown"}
        return False

    @staticmethod
    def _command(domain: str, command: str, parameters: dict) -> tuple[str, dict, str]:
        if not isinstance(parameters, dict):
            raise TypeError("command parameters must be an object")
        allowed = {
            "light": {"turn_on": ("turn_on", "on"), "turn_off": ("turn_off", "off")},
            "switch": {"turn_on": ("turn_on", "on"), "turn_off": ("turn_off", "off")},
            "climate": {
                "turn_on": ("turn_on", None),
                "turn_off": ("turn_off", "off"),
                "set_temperature": ("set_temperature", None),
                "set_hvac_mode": ("set_hvac_mode", None),
            },
            "cover": {
                "open": ("open_cover", "open"),
                "close": ("close_cover", "closed"),
                "stop": ("stop_cover", None),
                "set_position": ("set_cover_position", None),
            },
            "fan": {
                "turn_on": ("turn_on", "on"),
                "turn_off": ("turn_off", "off"),
                "set_percentage": ("set_percentage", None),
            },
            "media_player": {
                "turn_on": ("turn_on", None),
                "turn_off": ("turn_off", "off"),
                "play": ("media_play", "playing"),
                "pause": ("media_pause", "paused"),
                "stop": ("media_stop", "idle"),
                "set_volume": ("volume_set", None),
            },
        }
        command_map = allowed.get(domain, {})
        if command not in command_map:
            raise ValueError("command is not supported for this Home Assistant domain")
        service, expected_state = command_map[command]
        parameter_rules = {
            ("climate", "set_temperature"): ("temperature", 5, 35),
            ("cover", "set_position"): ("position", 0, 100),
            ("fan", "set_percentage"): ("percentage", 0, 100),
            ("media_player", "set_volume"): ("volume_level", 0, 1),
        }
        if command == "set_hvac_mode" and domain == "climate":
            if set(parameters) != {"hvac_mode"}:
                raise ValueError("only hvac_mode is accepted for this command")
            mode = parameters.get("hvac_mode")
            if mode not in {"off", "heat", "cool", "heat_cool", "auto", "dry", "fan_only"}:
                raise ValueError("unsupported HVAC mode")
            return service, {"hvac_mode": mode}, mode

        rule = parameter_rules.get((domain, command))
        if rule is None:
            if parameters:
                raise ValueError("this command does not accept parameters")
            return service, {}, expected_state
        key, minimum, maximum = rule
        value = parameters.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{key} must be numeric")
        if not minimum <= value <= maximum:
            raise ValueError(f"{key} must be between {minimum} and {maximum}")
        if set(parameters) != {key}:
            raise ValueError(f"only {key} is accepted for this command")
        return service, {key: value}, expected_state

    async def execute_control(
        self,
        *,
        entity_id: str,
        capability: str,
        command: str,
        parameters: dict,
    ) -> dict:
        domain = capability.split(".")[1]
        service, service_data, expected_state = self._command(domain, command, parameters)
        async with self._client() as client:
            response = await client.post(
                f"/api/services/{domain}/{service}",
                json={"entity_id": entity_id, **service_data},
            )
            response.raise_for_status()
            state = None
            verified = False
            for attempt in range(4):
                try:
                    state_response = await client.get(f"/api/states/{entity_id}")
                    state_response.raise_for_status()
                    state = state_response.json()
                except httpx.HTTPError:
                    if attempt == 3:
                        return {
                            "operation": capability,
                            "command": command,
                            "entity_id": entity_id,
                            "technical_success": True,
                            "verified": False,
                            "error": "postcondition_unavailable",
                        }
                if state is not None:
                    if not isinstance(state, dict) or state.get("entity_id") != entity_id:
                        raise TypeError("Home Assistant returned an invalid entity state")
                    verified = self._matches_postcondition(
                        domain=domain,
                        command=command,
                        expected_state=expected_state,
                        state=state,
                        service_data=service_data,
                    )
                    if verified:
                        break
                if attempt < 3:
                    await asyncio.sleep(0.25)
        actual_state = state.get("state") if isinstance(state, dict) else None

        return {
            "operation": capability,
            "command": command,
            "entity_id": entity_id,
            "technical_success": True,
            "verified": verified,
            "observed_state": actual_state,
        }

    async def health_check(self) -> dict:
        async with self._client() as client:
            response = await client.get("/api/")
            response.raise_for_status()
            return {"status": "healthy"}

    async def health_snapshot(self) -> dict[str, str]:
        async with self._client() as client:
            response = await client.get("/api/states")
            response.raise_for_status()
            states = response.json()
        if not isinstance(states, list):
            raise TypeError("Home Assistant returned an invalid entity list")
        return {
            str(state.get("entity_id")): (
                "offline" if state.get("state") in {"unavailable", "unknown"} else "healthy"
            )
            for state in states
            if isinstance(state, dict) and state.get("entity_id")
        }

    async def discover(self) -> list[dict]:
        async with self._client() as client:
            response = await client.get("/api/states")
            response.raise_for_status()
            states = response.json()
        if not isinstance(states, list):
            raise TypeError("Home Assistant returned an invalid entity list")
        results = []
        for state in states:
            if not isinstance(state, dict):
                continue
            entity_id = str(state.get("entity_id", ""))
            if "." not in entity_id:
                continue
            domain = entity_id.split(".", 1)[0]
            capabilities = [
                {"capability": f"home_assistant.{domain}.read", "read_write": "read", "risk_category": "low"}
            ]
            if domain in {"light", "switch", "climate", "cover", "fan", "media_player"}:
                capabilities.append(
                    {
                        "capability": f"home_assistant.{domain}.control",
                        "read_write": "write",
                        "risk_category": "medium",
                    }
                )
            attributes = state.get("attributes")
            if not isinstance(attributes, dict):
                attributes = {}
            results.append(
                {
                    "external_id": entity_id,
                    "name": str(attributes.get("friendly_name") or entity_id)[:200],
                    "device_type": domain[:80],
                    "adapter_name": self.name,
                    "location": attributes.get("area_id"),
                    "metadata": {"state": state.get("state"), "last_changed": state.get("last_changed")},
                    "capabilities": capabilities,
                }
            )
        return results
