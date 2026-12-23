from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import DecisionRecord


async def get_record(db: AsyncSession, record_id):
    return await db.scalar(select(DecisionRecord).where(DecisionRecord.id == record_id))
