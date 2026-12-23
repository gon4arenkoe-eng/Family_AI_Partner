from __future__ import annotations

import hashlib
import hmac
import threading
import time
from collections import OrderedDict
from collections.abc import Mapping


class SignatureError(PermissionError):
    pass


class ReplayCache:
    def __init__(self, *, ttl_seconds: int = 60, max_entries: int = 4096):
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self._items: OrderedDict[str, int] = OrderedDict()
        self._lock = threading.Lock()

    def accept(self, nonce: str, now: int) -> bool:
        with self._lock:
            cutoff = now - self.ttl_seconds
            while self._items:
                _, first_seen = next(iter(self._items.items()))
                if first_seen >= cutoff:
                    break
                self._items.popitem(last=False)
            if nonce in self._items:
                return False
            self._items[nonce] = now
            while len(self._items) > self.max_entries:
                self._items.popitem(last=False)
            return True


def constant_time_bearer_match(provided: str | None, token: str) -> bool:
    if not provided or not token:
        return False
    return hmac.compare_digest(provided, f"Bearer {token}")


def _signature(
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
    digest = hashlib.sha256(body).hexdigest()
    message = (
        f"{method.upper()}\n{path}\n{actor_id}\n{action_id}\n"
        f"{timestamp}\n{nonce}\n{digest}"
    ).encode()
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_signed_request(
    secret: str,
    *,
    method: str,
    path: str,
    headers: Mapping[str, str],
    body: bytes,
    replay_cache: ReplayCache,
    ttl_seconds: int = 60,
    now: int | None = None,
) -> tuple[str, str]:
    if len(secret) < 32:
        raise SignatureError("device signing is not configured")
    actor_id = headers.get("X-FamAI-Actor-ID", "").strip()
    action_id = headers.get("X-FamAI-Action-ID", "").strip()
    timestamp = headers.get("X-FamAI-Timestamp", "").strip()
    nonce = headers.get("X-FamAI-Nonce", "").strip()
    supplied = headers.get("X-FamAI-Signature", "").strip()
    if not all((actor_id, action_id, timestamp, nonce, supplied)):
        raise SignatureError("signed Core identity is required")
    try:
        timestamp_value = int(timestamp)
    except ValueError as exc:
        raise SignatureError("invalid request timestamp") from exc
    current = int(time.time()) if now is None else int(now)
    if abs(current - timestamp_value) > ttl_seconds:
        raise SignatureError("signed request expired")
    expected = _signature(
        secret,
        method=method,
        path=path,
        actor_id=actor_id,
        action_id=action_id,
        timestamp=timestamp,
        nonce=nonce,
        body=body,
    )
    if not hmac.compare_digest(expected, supplied):
        raise SignatureError("invalid Core signature")
    if not replay_cache.accept(nonce, current):
        raise SignatureError("replayed Core request")
    return actor_id, action_id
