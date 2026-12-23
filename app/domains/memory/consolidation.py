import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from .models import MemoryConsolidationLog


async def record_consolidation(
    db: AsyncSession,
    *,
    source_ids: list[uuid.UUID],
    result_id: uuid.UUID,
    strategy: str,
) -> MemoryConsolidationLog:
    item = MemoryConsolidationLog(
        source_ids=source_ids,
        result_id=result_id,
        strategy=strategy,
    )
    db.add(item)
    await db.commit()
    return item
