from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import get_settings
from app.domains.action.models import ActionRecord
from app.domains.identity.auth import new_secret_token, token_hash, verify_member_password

from .models import ActionConfirmation


class ConfirmationError(PermissionError):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def action_digest(action: ActionRecord) -> str:
    payload = {
        "action_id": str(action.id),
        "owner_id": str(action.owner_id),
        "capability": action.capability,
        "category": action.category,
        "domain": action.domain,
        "payload": action.payload_json,
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


async def issue_action_confirmation(
    db: AsyncSession,
    *,
    action: ActionRecord,
    member_id: uuid.UUID,
    password: str | None = None,
) -> tuple[str, ActionConfirmation]:
    if action.owner_id != member_id:
        raise ConfirmationError("Action belongs to another member")
    if action.status in {"completed", "failed", "quarantined"}:
        raise ConfirmationError("Action is already terminal")
    settings = get_settings()
    if not getattr(settings, "local_owner_mode", False):
        if not password or not await verify_member_password(
            db, member_id=member_id, password=password
        ):
            raise ConfirmationError("Password confirmation failed")

    raw_token = new_secret_token()
    row = ActionConfirmation(
        action_id=action.id,
        member_id=member_id,
        token_hash=token_hash(raw_token),
        action_digest=action_digest(action),
        expires_at=utcnow() + timedelta(seconds=settings.action_confirmation_ttl_seconds),
    )
    db.add(row)
    await db.flush()
    return raw_token, row


async def consume_action_confirmation(
    db: AsyncSession,
    *,
    action: ActionRecord,
    member_id: uuid.UUID,
    raw_token: str,
) -> bool:
    now = utcnow()
    row = await db.scalar(
        select(ActionConfirmation)
        .where(
            ActionConfirmation.token_hash == token_hash(raw_token),
            ActionConfirmation.action_id == action.id,
            ActionConfirmation.member_id == member_id,
            ActionConfirmation.used_at.is_(None),
            ActionConfirmation.expires_at > now,
        )
        .with_for_update()
    )
    if row is None:
        raise ConfirmationError("Confirmation token is invalid, expired, or already used")
    if row.action_digest != action_digest(action):
        raise ConfirmationError("Action changed after confirmation was issued")
    row.used_at = now
    await db.flush()
    return True
