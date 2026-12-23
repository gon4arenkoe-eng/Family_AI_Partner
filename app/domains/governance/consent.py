import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Consent


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def active_consent(db: AsyncSession, subject_id: uuid.UUID, granted_to: uuid.UUID, scope: str) -> Consent | None:
    items = (await db.scalars(select(Consent).where(Consent.subject_member_id == subject_id, Consent.granted_to == granted_to, Consent.scope == scope))).all()
    now = _now()
    for item in items:
        if item.revoked_at is not None or item.consumed_at is not None:
            continue
        if item.expires_at is not None and item.expires_at <= now:
            continue
        return item
    return None


async def revoke(db: AsyncSession, consent: Consent) -> None:
    if consent.revocable and consent.revoked_at is None:
        consent.revoked_at = _now()
        await db.flush()
