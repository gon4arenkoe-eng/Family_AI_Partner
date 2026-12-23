import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from .authorization import has_permission
from .models import Permission


class DelegationError(ValueError):
    pass


async def delegate(db: AsyncSession, delegator_id: uuid.UUID, delegatee_id: uuid.UUID, capability: str, scope: str, expires_at: datetime) -> Permission:
    if expires_at <= datetime.now(timezone.utc):
        raise DelegationError("delegation must expire in the future")
    if not await has_permission(db, delegator_id, capability, scope):
        raise DelegationError("delegator cannot delegate a capability/scope they do not hold")
    row = Permission(member_id=delegatee_id, capability=capability, scope=scope, granted_by=delegator_id, expires_at=expires_at)
    db.add(row)
    await db.flush()
    return row
