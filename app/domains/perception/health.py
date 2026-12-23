from datetime import datetime, timezone

import httpx
from sqlalchemy import select

from app.core.db.session import SessionLocal

from .adapters.registry import get_adapter
from .models import Device, DeviceHealthLog


def apply_health(device: Device, status: str) -> None:
    previous = device.health_status
    device.health_status = status
    if status == "healthy":
        device.last_seen_at = datetime.now(timezone.utc)
        device.trust_score = min(1.0, device.trust_score + 0.05)
    elif status in {"degraded", "offline"} and previous not in {"degraded", "offline"}:
        device.trust_score = max(0.0, device.trust_score - 0.25)
    device.trust_level = (
        "untrusted"
        if device.trust_score < 0.35
        else "trusted"
        if device.trust_score >= 0.8 and status == "healthy"
        else "verified"
    )


async def refresh_configured_adapter_health() -> int:
    updated = 0
    for name in ("home_assistant", "computer_agent"):
        try:
            adapter = get_adapter(name)
            status_snapshot = await adapter.health_snapshot()
            default_status = "offline"
        except (ValueError, TypeError, httpx.HTTPError):
            # Missing configuration and temporary network failures never stop the scheduler.
            status_snapshot, default_status = {}, "offline"
        async with SessionLocal() as session:
            devices = list((await session.scalars(select(Device).where(Device.adapter_name == name))).all())
            for device in devices:
                status = status_snapshot.get(device.external_id, default_status)
                if status not in {"healthy", "degraded", "offline", "unknown"}:
                    status = "unknown"
                previous = device.health_status
                apply_health(device, status)
                if previous != status:
                    session.add(
                        DeviceHealthLog(
                            device_id=device.id,
                            status=status,
                            details="Adapter health state changed",
                        )
                    )
            await session.commit()
            updated += len(devices)
    return updated
