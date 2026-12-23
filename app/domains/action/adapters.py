from .sandbox import SandboxRequest, sanitize_for_adapter


class SyntheticSafeAdapter:
    """Deterministic local adapter used by Gate 6; no external side effects."""

    def execute(self, tool_name: str, capability: str, payload: dict) -> dict:
        request = sanitize_for_adapter(SandboxRequest(tool_name=tool_name, payload=payload))
        return {
            "operation": capability,
            "tool": request.tool_name,
            "payload": request.payload,
            "technical_success": True,
            "verified": True,
        }
