import os
import uuid
from dataclasses import dataclass

import httpx

from app.core.config.settings import get_settings
from app.core.security.device_signing import canonical_json_bytes, signed_device_headers


@dataclass(frozen=True)
class DeviceGatewayConfig:
    url: str
    token: str | None
    timeout_seconds: float


def get_device_gateway_config() -> DeviceGatewayConfig:
    return DeviceGatewayConfig(
        url=os.getenv("FAMILY_AI_DEVICE_AGENT_URL", "").strip().rstrip("/"),
        token=os.getenv("FAMILY_AI_DEVICE_AGENT_TOKEN") or None,
        timeout_seconds=float(os.getenv("FAMILY_AI_DEVICE_AGENT_TIMEOUT", "30")),
    )


def device_status() -> dict:
    cfg = get_device_gateway_config()
    return {
        "configured": bool(cfg.url),
        "url": cfg.url or None,
        "token_present": bool(cfg.token),
    }


async def call_agent(
    method: str,
    path: str,
    payload: dict | None = None,
    actor_id: str | None = None,
) -> dict:
    cfg = get_device_gateway_config()
    if not cfg.url:
        raise RuntimeError("Device Agent is not configured")
    headers: dict[str, str] = {}
    if cfg.token:
        headers["Authorization"] = f"Bearer {cfg.token}"

    body = canonical_json_bytes(payload) if payload is not None else b""
    if actor_id:
        headers.update(
            signed_device_headers(
                get_settings().device_signing_secret,
                method=method,
                path=path,
                actor_id=actor_id,
                action_id=f"read:{uuid.uuid4()}",
                body=body,
            )
        )
    if payload is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"

    try:
        async with httpx.AsyncClient(timeout=cfg.timeout_seconds) as client:
            response = await client.request(
                method,
                f"{cfg.url}{path}",
                headers=headers,
                content=body if payload is not None else None,
            )
    except httpx.TimeoutException as exc:
        raise RuntimeError("Device Agent timeout") from exc
    except httpx.NetworkError as exc:
        raise RuntimeError("Device Agent is unreachable") from exc

    if response.is_error:
        try:
            error_payload = response.json()
        except ValueError:
            detail = response.text[:500]
        else:
            detail = (
                error_payload.get("error") or error_payload.get("detail")
                if isinstance(error_payload, dict)
                else response.text[:500]
            )
        raise RuntimeError(
            f"Device Agent {response.status_code}: {detail or response.reason_phrase}"
        )
    return response.json()
