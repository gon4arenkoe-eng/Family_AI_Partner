from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from collections.abc import Mapping


def canonical_json_bytes(payload: dict | None) -> bytes:
    if payload is None:
        return b""
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


def request_signature(
    secret: str,
    *,
    method: str,
    path: str,
    actor_id: str,
    action_id: str,
    timestamp: str,
    nonce: str,
    body: bytes,
) -> str:
    if len(secret) < 32:
        raise ValueError("device signing secret must contain at least 32 characters")
    digest = hashlib.sha256(body).hexdigest()
    message = (
        f"{method.upper()}\n{path}\n{actor_id}\n{action_id}\n"
        f"{timestamp}\n{nonce}\n{digest}"
    ).encode()
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def signed_device_headers(
    secret: str,
    *,
    method: str,
    path: str,
    actor_id: str,
    action_id: str,
    body: bytes,
    now: int | None = None,
    nonce: str | None = None,
) -> dict[str, str]:
    timestamp = str(int(time.time()) if now is None else int(now))
    nonce = nonce or uuid.uuid4().hex
    signature = request_signature(
        secret,
        method=method,
        path=path,
        actor_id=actor_id,
        action_id=action_id,
        timestamp=timestamp,
        nonce=nonce,
        body=body,
    )
    return {
        "X-FamAI-Actor-ID": actor_id,
        "X-FamAI-Action-ID": action_id,
        "X-FamAI-Timestamp": timestamp,
        "X-FamAI-Nonce": nonce,
        "X-FamAI-Signature": signature,
    }


def signature_fields(headers: Mapping[str, str]) -> tuple[str, str, str, str, str]:
    return (
        headers.get("X-FamAI-Actor-ID", ""),
        headers.get("X-FamAI-Action-ID", ""),
        headers.get("X-FamAI-Timestamp", ""),
        headers.get("X-FamAI-Nonce", ""),
        headers.get("X-FamAI-Signature", ""),
    )
