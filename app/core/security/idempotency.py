import hashlib
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import get_settings
from app.core.db.models import IdempotencyKey


class IdempotencyConflict(Exception):
    pass


def request_hash(payload: object) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def lookup(
    session: AsyncSession,
    *,
    actor_id: str,
    scope: str,
    key: str,
    payload_hash: str,
):
    row = await session.scalar(
        select(IdempotencyKey).where(
            IdempotencyKey.actor_id == actor_id,
            IdempotencyKey.scope == scope,
            IdempotencyKey.key == key,
        )
    )
    if row is None:
        return None
    if row.request_hash != payload_hash:
        raise IdempotencyConflict("same key used with different payload")
    return row


async def reserve(
    session: AsyncSession,
    *,
    actor_id: str,
    scope: str,
    key: str,
    payload_hash: str,
):
    settings = get_settings()
    row = IdempotencyKey(
        actor_id=actor_id,
        scope=scope,
        key=key,
        request_hash=payload_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.idempotency_ttl_hours),
    )
    session.add(row)
    await session.flush()
    return row
