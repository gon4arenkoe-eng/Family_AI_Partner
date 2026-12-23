import base64
import hashlib
import hmac
import json
import time
import uuid
from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import get_settings

from .auth import session_member
from .models import Member, Role


@dataclass(frozen=True)
class ActorCredential:
    source: Literal["bearer", "cookie", "legacy"]
    value: str


async def actor_credential(
    request: Request,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    legacy_actor: Annotated[str | None, Header(alias="X-Actor-ID")] = None,
) -> ActorCredential | None:
    session_cookie = request.cookies.get(get_settings().auth_cookie_name)
    if authorization:
        scheme, _, value = authorization.partition(" ")
        if scheme.casefold() != "bearer" or not value.strip():
            raise HTTPException(status_code=401, detail="Invalid Authorization header")
        return ActorCredential("bearer", value.strip())
    if session_cookie:
        return ActorCredential("cookie", session_cookie)
    if legacy_actor:
        return ActorCredential("legacy", legacy_actor.strip())
    return None


ActorHeader = Annotated[ActorCredential | None, Depends(actor_credential)]


@dataclass(frozen=True)
class Actor:
    id: uuid.UUID
    family_id: uuid.UUID
    role: Role


async def resolve_actor(
    db: AsyncSession,
    actor_header: ActorCredential | str | None,
) -> Actor:
    settings = get_settings()
    if getattr(settings, "local_owner_mode", False):
        owners = (
            await db.scalars(
                select(Member)
                .where(Member.role == Role.OWNER)
                .order_by(Member.created_at)
            )
        ).all()
        if len(owners) != 1:
            raise HTTPException(
                status_code=503,
                detail=f"Local owner mode requires exactly one owner; found {len(owners)}",
            )
        member = owners[0]
        return Actor(id=member.id, family_id=member.family_id, role=member.role)

    if actor_header is None:
        raise HTTPException(status_code=401, detail="Authentication required")

    credential = (
        actor_header
        if isinstance(actor_header, ActorCredential)
        else ActorCredential("legacy", actor_header)
    )
    member: Member | None = None
    if credential.source in {"bearer", "cookie"}:
        if credential.source == "bearer" and credential.value.count(".") == 2:
            actor_id = _actor_from_signed_token(
                credential.value,
                settings.auth_jwt_secret,
                issuer=settings.auth_jwt_issuer,
                audience=settings.auth_jwt_audience,
            )
            member = await db.scalar(select(Member).where(Member.id == actor_id))
        else:
            member = await session_member(db, credential.value)
    elif credential.source == "legacy":
        allowed_env = settings.app_env.casefold() in {"local", "development", "test"}
        if not (settings.allow_legacy_actor_header and allowed_env):
            raise HTTPException(status_code=401, detail="Legacy actor header is disabled")
        try:
            actor_id = uuid.UUID(credential.value)
        except ValueError as exc:
            raise HTTPException(status_code=401, detail="Invalid actor identity") from exc
        member = await db.scalar(select(Member).where(Member.id == actor_id))

    if member is None:
        raise HTTPException(status_code=401, detail="Unknown or expired actor identity")
    return Actor(id=member.id, family_id=member.family_id, role=member.role)


def _actor_from_signed_token(
    token: str,
    secret: str,
    *,
    issuer: str,
    audience: str,
) -> uuid.UUID:
    """Validate a compact HS256 JWT and return its subject UUID."""
    if len(secret) < 32:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    try:
        header_b64, payload_b64, signature_b64 = token.split(".")
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
        supplied = _decode_base64url(signature_b64)
        if not hmac.compare_digest(expected, supplied):
            raise ValueError("invalid signature")
        header = json.loads(_decode_base64url(header_b64))
        claims = json.loads(_decode_base64url(payload_b64))
        if not isinstance(header, dict) or not isinstance(claims, dict):
            raise TypeError("invalid token claims")
        if header.get("alg") != "HS256":
            raise ValueError("unsupported algorithm")
        if not isinstance(claims.get("exp"), int) or claims["exp"] <= int(time.time()):
            raise ValueError("expired token")
        if claims.get("iss") != issuer or claims.get("aud") != audience:
            raise ValueError("issuer or audience mismatch")
        if not isinstance(claims.get("sub"), str):
            raise TypeError("subject is required")
        return uuid.UUID(claims["sub"])
    except (
        ValueError,
        TypeError,
        KeyError,
        UnicodeError,
        AttributeError,
        json.JSONDecodeError,
    ) as exc:
        raise HTTPException(status_code=401, detail="Invalid actor token") from exc


def _decode_base64url(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def same_family(actor: Actor, member: Member) -> bool:
    return actor.family_id == member.family_id


def require_owner(actor: Actor) -> None:
    if actor.role is not Role.OWNER:
        raise HTTPException(status_code=403, detail="Owner role required")
