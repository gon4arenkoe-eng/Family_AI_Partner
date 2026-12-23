import json

from redis.asyncio import Redis

from app.core.config.settings import get_settings


class RedisEventBus:
    def __init__(self, redis: Redis):
        self.redis = redis
        self.settings = get_settings()

    async def publish(self, event_type: str, event_id: str, correlation_id: str, payload: dict) -> str:
        msg_id = await self.redis.xadd(
            self.settings.redis_stream,
            {
                "event_id": event_id,
                "event_type": event_type,
                "correlation_id": correlation_id,
                "payload": json.dumps(payload, ensure_ascii=False),
            },
        )
        return msg_id.decode() if isinstance(msg_id, bytes) else str(msg_id)

    async def ensure_group(self) -> None:
        try:
            await self.redis.xgroup_create(
                self.settings.redis_stream,
                self.settings.redis_group,
                id="0",
                mkstream=True,
            )
        except Exception as exc:
            if "BUSYGROUP" not in str(exc):
                raise
