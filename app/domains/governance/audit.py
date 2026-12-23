import hashlib
import json
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.models import AuditLog

SECRET_KEYS = {"password", "secret", "token", "api_key", "authorization", "cookie"}


def redact(value):
    if isinstance(value, dict):
        return {k: ("[REDACTED]" if k.lower() in SECRET_KEYS else redact(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value


def canonical_payload(payload: dict) -> str:
    return json.dumps(redact(payload), sort_keys=True, separators=(",", ":"), default=str)


async def append_audit(db: AsyncSession, correlation_id: uuid.UUID, actor_id: str | None, action_type: str, payload: dict) -> AuditLog:
    prev = await db.scalar(select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(1))
    previous_hash = prev.record_hash if prev else None
    clean = canonical_payload(payload)
    payload_hash = hashlib.sha256(clean.encode()).hexdigest()
    material = f"{previous_hash or ''}|{correlation_id}|{actor_id or ''}|{action_type}|{payload_hash}"
    record_hash = hashlib.sha256(material.encode()).hexdigest()
    row = AuditLog(correlation_id=correlation_id, actor_id=actor_id, action_type=action_type, payload_hash=payload_hash, record_hash=record_hash, previous_hash=previous_hash)
    db.add(row); await db.flush(); return row


async def verify_chain(db: AsyncSession) -> bool:
    rows = (await db.scalars(select(AuditLog).order_by(AuditLog.created_at.asc(), AuditLog.id.asc()))).all()
    prev = None
    for row in rows:
        if row.previous_hash != prev:
            return False
        material = f"{prev or ''}|{row.correlation_id}|{row.actor_id or ''}|{row.action_type}|{row.payload_hash}"
        expected = hashlib.sha256(material.encode()).hexdigest()
        if row.record_hash != expected:
            return False
        prev = row.record_hash
    return True
