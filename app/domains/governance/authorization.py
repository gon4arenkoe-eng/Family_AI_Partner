import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Permission


async def has_permission(db: AsyncSession, member_id: uuid.UUID, capability: str, scope: str) -> bool:
    rows = (await db.scalars(select(Permission).where(Permission.member_id == member_id, Permission.capability == capability))).all()
    now = datetime.now(timezone.utc)
    for row in rows:
        if row.expires_at is not None and row.expires_at <= now:
            continue
        if row.scope in {"*", scope}:
            return True
    return False
