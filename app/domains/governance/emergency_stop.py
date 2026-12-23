import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.identity.models import Role

from .models import EmergencyStop

ALLOWED_STOP_ROLES = {Role.OWNER, Role.ADULT}


def may_control_stop(role: Role) -> bool:
    return role in ALLOWED_STOP_ROLES


async def active_stop(db: AsyncSession, scope: str = "all") -> EmergencyStop | None:
    return await db.scalar(select(EmergencyStop).where(EmergencyStop.active.is_(True), EmergencyStop.scope.in_(["all", scope])).order_by(EmergencyStop.triggered_at.desc()))


async def trigger(db: AsyncSession, actor_id: uuid.UUID, role: Role, scope: str = "all") -> EmergencyStop:
    if not may_control_stop(role):
        raise PermissionError("role cannot control emergency stop")
    row = EmergencyStop(triggered_by=actor_id, scope=scope, active=True)
    db.add(row); await db.flush(); return row


async def release(db: AsyncSession, row: EmergencyStop, role: Role) -> None:
    if not may_control_stop(role):
        raise PermissionError("role cannot control emergency stop")
    row.active = False
    row.released_at = datetime.now(timezone.utc)
    await db.flush()
