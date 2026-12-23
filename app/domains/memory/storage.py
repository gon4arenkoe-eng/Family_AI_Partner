import json
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from .contradiction import detect_contradictions
from .embeddings import provider
from .models import EpistemicStatus, MemoryLineage, MemoryObject, MemoryType
from .provenance import validate_provenance
from .security import encrypt_content


@dataclass(frozen=True)
class StoredMemory:
    memory: MemoryObject
    contradiction_ids: list[uuid.UUID]


class MemoryStore:
    async def write(
        self,
        db: AsyncSession,
        *,
        owner_id: uuid.UUID,
        memory_type: MemoryType,
        content: dict,
        epistemic_status: EpistemicStatus,
        confidence: float,
        importance: float,
        source: str,
        provenance: dict,
        privacy_domain: str,
        valid_from: datetime | None,
        valid_until: datetime | None,
        derived_from_ids: list[uuid.UUID],
        transformation_type: str | None,
        is_sensitive: bool,
    ) -> StoredMemory:
        validate_provenance(provenance)

        subject = content.get("subject")
        searchable_content = content
        ciphertext = None
        if is_sensitive:
            ciphertext = encrypt_content(content)
            searchable_content = {
                "subject": subject,
                "redacted": True,
            }

        memory = MemoryObject(
            owner_id=owner_id,
            memory_type=memory_type,
            content=searchable_content,
            content_ciphertext=ciphertext,
            is_sensitive=is_sensitive,
            embedding=provider.embed(json.dumps(content, ensure_ascii=False, sort_keys=True)),
            epistemic_status=epistemic_status,
            confidence=confidence,
            importance=importance,
            source=source,
            provenance_json=provenance,
            privacy_domain=privacy_domain,
            subject_key=str(subject) if subject is not None else None,
            valid_from=valid_from,
            valid_until=valid_until,
        )
        db.add(memory)
        await db.flush()

        if derived_from_ids:
            db.add(
                MemoryLineage(
                    memory_object_id=memory.id,
                    derived_from_ids=derived_from_ids,
                    transformation_type=transformation_type or "derived",
                )
            )

        conflicts = await detect_contradictions(db, new_object=memory)
        await db.commit()
        return StoredMemory(
            memory=memory,
            contradiction_ids=[item.id for item in conflicts],
        )
