from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Device


async def list_devices(db: AsyncSession, *, family_id=None) -> list[Device]:
    query = select(Device).where(Device.family_id == family_id).order_by(Device.registered_at)
    return list((await db.scalars(query)).all())
