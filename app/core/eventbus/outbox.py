import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.models import EventOutbox


def enqueue_event(
    session: AsyncSession,
    *,
    event_type: str,
    correlation_id: uuid.UUID,
    payload: dict,
) -> EventOutbox:
    row = EventOutbox(
        event_type=event_type,
        payload=payload,
        correlation_id=correlation_id,
        status="pending",
    )
    session.add(row)
    return row
