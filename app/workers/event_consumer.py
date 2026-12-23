import asyncio
import json
import os
import socket
import uuid

from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError

from app.core.config.settings import get_settings
from app.core.db.models import ProcessedEvent
from app.core.db.session import SessionLocal
from app.core.eventbus.redis_streams import RedisEventBus

settings = get_settings()
CONSUMER = os.getenv(
    "WORKER_CONSUMER_NAME",
    socket.gethostname(),
)


async def handle_event(
    event_id: str,
    event_type: str,
    payload: dict,
) -> bool:
    del event_type
    del payload

    async with SessionLocal() as session:
        existing = await session.get(
            ProcessedEvent,
            {
                "event_id": uuid.UUID(event_id),
                "consumer": "platform-effect-consumer",
            },
        )

        if existing:
            return False

        session.add(
            ProcessedEvent(
                event_id=uuid.UUID(event_id),
                consumer="platform-effect-consumer",
            )
        )

        try:
            await session.commit()
            return True
        except IntegrityError:
            await session.rollback()
            return False


async def run_forever():
    redis = Redis.from_url(settings.redis_url)
    bus = RedisEventBus(redis)
    await bus.ensure_group()

    try:
        while True:
            # Recover messages left pending by a consumer that died before
            # acknowledging them. handle_event is idempotent, so reclaiming
            # after the database commit but before XACK is safe.
            claimed = await redis.xautoclaim(
                settings.redis_stream,
                settings.redis_group,
                CONSUMER,
                min_idle_time=30_000,
                start_id="0-0",
                count=10,
            )
            if len(claimed) > 1 and claimed[1]:
                await _process_entries(redis, claimed[1])

            messages = await redis.xreadgroup(
                settings.redis_group,
                CONSUMER,
                {settings.redis_stream: ">"},
                count=10,
                block=1000,
            )

            for _, entries in messages:
                await _process_entries(redis, entries)
    finally:
        await redis.aclose()


async def _process_entries(redis: Redis, entries: list[tuple]) -> None:
    for message_id, fields in entries:
        decoded = {
            key.decode() if isinstance(key, bytes) else key:
            value.decode() if isinstance(value, bytes) else value
            for key, value in fields.items()
        }
        await handle_event(
            decoded["event_id"],
            decoded["event_type"],
            json.loads(decoded["payload"]),
        )
        await redis.xack(settings.redis_stream, settings.redis_group, message_id)


if __name__ == "__main__":
    asyncio.run(run_forever())
