from pathlib import Path

import pytest

from app.core.security.device_signing import (
    canonical_json_bytes,
    signed_device_headers,
)
from apps.device_agent.signing import (
    ReplayCache,
    SignatureError,
    constant_time_bearer_match,
    verify_signed_request,
)


def test_core_device_signature_round_trip_and_replay_block():
    secret = "s" * 48
    body = canonical_json_bytes({"command": "run", "parameters": {"x": 1}})
    headers = signed_device_headers(
        secret,
        method="POST",
        path="/v1/shell",
        actor_id="actor-1",
        action_id="action-1",
        body=body,
        now=1000,
        nonce="nonce-1",
    )
    cache = ReplayCache(ttl_seconds=60)
    actor, action = verify_signed_request(
        secret,
        method="POST",
        path="/v1/shell",
        headers=headers,
        body=body,
        replay_cache=cache,
        ttl_seconds=60,
        now=1000,
    )
    assert actor == "actor-1"
    assert action == "action-1"
    with pytest.raises(SignatureError, match="replayed"):
        verify_signed_request(
            secret,
            method="POST",
            path="/v1/shell",
            headers=headers,
            body=body,
            replay_cache=cache,
            ttl_seconds=60,
            now=1000,
        )


def test_core_device_signature_rejects_payload_tamper():
    secret = "s" * 48
    body = canonical_json_bytes({"target": "notepad.exe"})
    headers = signed_device_headers(
        secret,
        method="POST",
        path="/v1/apps/launch",
        actor_id="actor-1",
        action_id="action-1",
        body=body,
        now=1000,
        nonce="nonce-2",
    )
    with pytest.raises(SignatureError, match="signature"):
        verify_signed_request(
            secret,
            method="POST",
            path="/v1/apps/launch",
            headers=headers,
            body=canonical_json_bytes({"target": "powershell.exe"}),
            replay_cache=ReplayCache(ttl_seconds=60),
            ttl_seconds=60,
            now=1000,
        )


def test_core_device_signature_rejects_expired_request():
    secret = "s" * 48
    headers = signed_device_headers(
        secret,
        method="GET",
        path="/v1/screen",
        actor_id="actor-1",
        action_id="read-1",
        body=b"",
        now=1000,
        nonce="nonce-3",
    )
    with pytest.raises(SignatureError, match="expired"):
        verify_signed_request(
            secret,
            method="GET",
            path="/v1/screen",
            headers=headers,
            body=b"",
            replay_cache=ReplayCache(ttl_seconds=60),
            ttl_seconds=60,
            now=1061,
        )


def test_device_bearer_uses_constant_time_comparison_contract():
    assert constant_time_bearer_match("Bearer device-secret", "device-secret")
    assert not constant_time_bearer_match("Bearer other", "device-secret")
    source = Path("apps/device_agent/main.py").read_text(encoding="utf-8")
    assert 'b.get("approved")' not in source
    assert "constant_time_bearer_match" in source
    assert "verify_signed_request" in source
