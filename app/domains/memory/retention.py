from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import MemoryObject, MemoryRetentionPolicy, MemoryType


async def policy_for(
    db: AsyncSession,
    memory_type: MemoryType,
) -> MemoryRetentionPolicy:
    policy = await db.scalar(
        select(MemoryRetentionPolicy).where(
            MemoryRetentionPolicy.memory_type == memory_type
        )
    )
    if policy is None:
        raise RuntimeError(f"Missing retention policy for {memory_type.value}")
    return policy


async def apply_retention(db: AsyncSession) -> int:
    now = datetime.now(timezone.utc)
    policies = (await db.scalars(select(MemoryRetentionPolicy))).all()
    changed = 0

    for policy in policies:
        if policy.ttl_seconds is None:
            continue
        cutoff = now - timedelta(seconds=policy.ttl_seconds)
        objects = (
            await db.scalars(
                select(MemoryObject).where(
                    MemoryObject.memory_type == policy.memory_type,
                    MemoryObject.created_at < cutoff,
                    MemoryObject.valid_until.is_(None),
                )
            )
        ).all()
        for item in objects:
            item.valid_until = now
            changed += 1

    await db.commit()
    return changed
