import asyncio
from datetime import datetime, timezone

from sqlalchemy import delete

from app.core.config.settings import get_settings
from app.core.db.models import IdempotencyKey
from app.core.db.session import SessionLocal
from app.domains.identity import models as identity_models  # noqa: F401
from app.domains.perception.health import refresh_configured_adapter_health

settings = get_settings()


async def cleanup_expired_idempotency_keys() -> int:
    async with SessionLocal() as session:
        result = await session.execute(
            delete(IdempotencyKey).where(
                IdempotencyKey.expires_at.is_not(None),
                IdempotencyKey.expires_at < datetime.now(timezone.utc),
            )
        )
        await session.commit()
        return int(result.rowcount or 0)


async def run_forever():
    while True:
        await cleanup_expired_idempotency_keys()
        await refresh_configured_adapter_health()
        await asyncio.sleep(max(settings.scheduler_interval_seconds, 60))


if __name__ == "__main__":
    asyncio.run(run_forever())
