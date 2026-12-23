import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import MemoryLineage


async def get_lineage(db: AsyncSession, memory_id: uuid.UUID) -> list[MemoryLineage]:
    return (
        await db.scalars(
            select(MemoryLineage).where(
                MemoryLineage.memory_object_id == memory_id
            )
        )
    ).all()
