import asyncio
from datetime import datetime, timezone

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select

from app.core.config.settings import get_settings
from app.core.db.models import EventOutbox
from app.core.db.session import SessionLocal
from app.core.eventbus.redis_streams import RedisEventBus
from app.core.telemetry.metrics import WORKER_HEARTBEAT

settings = get_settings()


async def publish_batch(limit: int = 50) -> int:
    redis = Redis.from_url(settings.redis_url)
    bus = RedisEventBus(redis)
    await bus.ensure_group()
    published = 0

    try:
        async with SessionLocal() as session:
            rows = (
                await session.scalars(
                    select(EventOutbox)
                    .where(EventOutbox.status == "pending")
                    .order_by(EventOutbox.created_at)
                    .limit(limit)
                    .with_for_update(skip_locked=True)
                )
            ).all()

            for row in rows:
                try:
                    await bus.publish(
                        row.event_type,
                        str(row.event_id),
                        str(row.correlation_id),
                        row.payload,
                    )
                    row.status = "published"
                    row.attempts += 1
                    row.published_at = datetime.now(timezone.utc)
                    row.last_error = None
                    published += 1
                except RedisError as exc:
                    row.attempts += 1
                    row.last_error = str(exc)

            await session.commit()

        WORKER_HEARTBEAT.set(
            datetime.now(timezone.utc).timestamp()
        )
        return published
    finally:
        await redis.aclose()


async def run_forever():
    while True:
        await publish_batch()
        await asyncio.sleep(settings.outbox_poll_seconds)


if __name__ == "__main__":
    asyncio.run(run_forever())
