from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import MemoryContradiction, MemoryObject


def values_conflict(a: dict, b: dict) -> bool:
    return (
        a.get("subject") is not None
        and a.get("subject") == b.get("subject")
        and a.get("value") != b.get("value")
    )


async def detect_contradictions(
    db: AsyncSession,
    *,
    new_object: MemoryObject,
) -> list[MemoryContradiction]:
    if not new_object.subject_key:
        return []

    previous = (
        await db.scalars(
            select(MemoryObject).where(
                MemoryObject.owner_id == new_object.owner_id,
                MemoryObject.subject_key == new_object.subject_key,
                MemoryObject.id != new_object.id,
                MemoryObject.superseded_by.is_(None),
            )
        )
    ).all()

    conflicts: list[MemoryContradiction] = []
    for item in previous:
        if values_conflict(item.content, new_object.content):
            conflict = MemoryContradiction(
                object_a_id=item.id,
                object_b_id=new_object.id,
            )
            db.add(conflict)
            conflicts.append(conflict)

    await db.flush()
    return conflicts
