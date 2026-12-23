import json
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.identity.service import Actor

from .embeddings import provider
from .models import MemoryObject, MemoryType
from .privacy_filter import privacy_clause
from .ranking import rank


@dataclass(frozen=True)
class MemoryBudget:
    max_items: int = 8
    max_chars: int = 8000


class MemoryRetriever:
    async def search(
        self,
        db: AsyncSession,
        *,
        actor: Actor,
        query: str,
        owner_id: uuid.UUID | None = None,
        memory_type: MemoryType | None = None,
        privacy_domain: str | None = None,
        valid_at: datetime | None = None,
        budget: MemoryBudget | None = None,
    ) -> list[MemoryObject]:
        budget = budget or MemoryBudget()
        query_embedding = provider.embed(query)
        distance = MemoryObject.embedding.cosine_distance(query_embedding)

        stmt = (
            select(MemoryObject, distance.label("distance"))
            .where(privacy_clause(actor_id=actor.id, actor_family_id=actor.family_id))
            .where(MemoryObject.superseded_by.is_(None))
        )

        if owner_id is not None:
            stmt = stmt.where(MemoryObject.owner_id == owner_id)
        if memory_type is not None:
            stmt = stmt.where(MemoryObject.memory_type == memory_type)
        if privacy_domain is not None:
            stmt = stmt.where(MemoryObject.privacy_domain == privacy_domain)
        if valid_at is not None:
            stmt = stmt.where(
                (MemoryObject.valid_from.is_(None) | (MemoryObject.valid_from <= valid_at)),
                (MemoryObject.valid_until.is_(None) | (MemoryObject.valid_until >= valid_at)),
            )

        rows = (await db.execute(stmt.order_by(distance).limit(100))).all()

        ranked = sorted(
            rows,
            key=lambda row: rank(row[0], max(0.0, 1.0 - float(row[1] or 0.0))),
            reverse=True,
        )

        selected: list[MemoryObject] = []
        used_chars = 0
        for memory, _distance in ranked:
            size = len(json.dumps(memory.content, ensure_ascii=False))
            if selected and used_chars + size > budget.max_chars:
                continue
            selected.append(memory)
            used_chars += size
            if len(selected) >= budget.max_items:
                break

        return selected
