import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import get_settings
from app.core.db.models import EventOutbox, PlatformEffect
from app.core.db.session import get_db
from app.core.eventbus.outbox import enqueue_event
from app.core.security.idempotency import (
    IdempotencyConflict,
    lookup,
    request_hash,
    reserve,
)
from app.core.security.internal_api import require_internal_api_key

router = APIRouter()
settings = get_settings()

DbSession = Annotated[AsyncSession, Depends(get_db)]
IdempotencyHeader = Annotated[
    str | None,
    Header(alias="Idempotency-Key"),
]


class PingMutation(BaseModel):
    effect_key: str
    value: str


@router.get("/version")
async def version():
    return {
        "request_id": str(uuid.uuid4()),
        "status": "success",
        "data": {"version": settings.app_version},
        "error": None,
    }


@router.post("/platform/ping")
async def platform_ping(
    body: PingMutation,
    request: Request,
    db: DbSession,
    idempotency_key: IdempotencyHeader = None,
    _internal_auth: None = Depends(require_internal_api_key),
):
    if not idempotency_key:
        raise HTTPException(status_code=400, detail="Idempotency-Key is required")

    actor_id = "phase1-verifier"
    scope = "POST:/api/v1/platform/ping"
    payload = body.model_dump()
    p_hash = request_hash(payload)

    try:
        existing = await lookup(
            db,
            actor_id=actor_id,
            scope=scope,
            key=idempotency_key,
            payload_hash=p_hash,
        )
    except IdempotencyConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if existing and existing.response is not None:
        return existing.response

    async with db.begin_nested():
        idem = existing or await reserve(
            db,
            actor_id=actor_id,
            scope=scope,
            key=idempotency_key,
            payload_hash=p_hash,
        )

        existing_effect = await db.scalar(
            select(PlatformEffect).where(
                PlatformEffect.effect_key == body.effect_key
            )
        )

        if existing_effect is None:
            effect = PlatformEffect(
                effect_key=body.effect_key,
                payload={"value": body.value},
            )
            db.add(effect)

            enqueue_event(
                db,
                event_type="platform.effect_created.v1",
                correlation_id=uuid.UUID(request.state.correlation_id),
                payload={
                    "effect_key": body.effect_key,
                    "value": body.value,
                },
            )

        response = {
            "request_id": request.state.correlation_id,
            "status": "success",
            "data": {
                "effect_key": body.effect_key,
                "value": body.value,
            },
            "error": None,
        }

        idem.response = response
        idem.status_code = 200

    await db.commit()
    return response


@router.get("/platform/effects/count")
async def effects_count(db: DbSession, _internal_auth: None = Depends(require_internal_api_key)):
    count = await db.scalar(
        select(func.count()).select_from(PlatformEffect)
    )
    return {"count": int(count or 0)}


@router.get("/platform/outbox")
async def outbox_status(db: DbSession, _internal_auth: None = Depends(require_internal_api_key)):
    pending = await db.scalar(
        select(func.count())
        .select_from(EventOutbox)
        .where(EventOutbox.status == "pending")
    )

    published = await db.scalar(
        select(func.count())
        .select_from(EventOutbox)
        .where(EventOutbox.status == "published")
    )

    return {
        "pending": int(pending or 0),
        "published": int(published or 0),
    }
