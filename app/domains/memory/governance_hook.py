import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.governance.authorization import has_permission


async def authorize_memory_write(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID,
    owner_id: uuid.UUID,
    memory_type: str,
    privacy_domain: str,
) -> bool:
    if actor_id == owner_id:
        return True
    scope = f"{memory_type}:{privacy_domain}"
    return await has_permission(db, actor_id, "memory.write", scope)
