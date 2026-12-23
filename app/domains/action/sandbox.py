from dataclasses import dataclass


@dataclass(frozen=True)
class SandboxRequest:
    tool_name: str
    payload: dict


def sanitize_for_adapter(request: SandboxRequest) -> SandboxRequest:
    forbidden = {"password", "secret", "token", "api_key", "authorization", "cookie"}
    clean = {key: value for key, value in request.payload.items() if key.lower() not in forbidden}
    return SandboxRequest(tool_name=request.tool_name, payload=clean)
