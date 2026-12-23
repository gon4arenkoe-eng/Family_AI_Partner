from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import get_settings

from .models import AuthCredential, AuthSession, EnrollmentToken, Member


class AuthenticationError(PermissionError):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def normalize_login_name(value: str) -> str:
    value = value.strip().casefold()
    if not 3 <= len(value) <= 80:
        raise ValueError("login_name must contain 3-80 characters")
    if any(ch.isspace() for ch in value) or "/" in value or "\\" in value:
        raise ValueError("login_name cannot contain whitespace or slashes")
    return value


def _password_bytes(password: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("password must be a string")
    if not 10 <= len(password) <= 256:
        raise ValueError("password must contain 10-256 characters")
    return password.encode("utf-8")


def hash_password(password: str) -> str:
    raw = _password_bytes(password)
    salt = secrets.token_bytes(16)
    n, r, p = 2**14, 8, 1
    derived = hashlib.scrypt(raw, salt=salt, n=n, r=r, p=p, dklen=32)
    return f"scrypt${n}${r}${p}${salt.hex()}${derived.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        _, n_text, r_text, p_text, salt_hex, expected_hex = encoded.split("$", 5)
        raw = _password_bytes(password)
        actual = hashlib.scrypt(
            raw,
            salt=bytes.fromhex(salt_hex),
            n=int(n_text),
            r=int(r_text),
            p=int(p_text),
            dklen=32,
        )
        return hmac.compare_digest(actual, bytes.fromhex(expected_hex))
    except (ValueError, TypeError):
        return False


def new_secret_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def credential_for_login(db: AsyncSession, login_name: str) -> AuthCredential | None:
    normalized = normalize_login_name(login_name)
    return await db.scalar(select(AuthCredential).where(AuthCredential.login_name == normalized))


async def credential_for_member(db: AsyncSession, member_id: uuid.UUID) -> AuthCredential | None:
    return await db.scalar(select(AuthCredential).where(AuthCredential.member_id == member_id))


async def authenticate(
    db: AsyncSession,
    *,
    login_name: str,
    password: str,
) -> Member:
    settings = get_settings()
    credential = await credential_for_login(db, login_name)
    now = utcnow()
    if credential is None or not credential.enabled:
        raise AuthenticationError("Invalid login or password")
    if credential.locked_until is not None and credential.locked_until > now:
        raise AuthenticationError("Account is temporarily locked")
    if not verify_password(password, credential.password_hash):
        credential.failed_attempts += 1
        if credential.failed_attempts >= settings.auth_max_failed_attempts:
            credential.locked_until = now + timedelta(minutes=settings.auth_lockout_minutes)
            credential.failed_attempts = 0
        await db.commit()
        raise AuthenticationError("Invalid login or password")

    credential.failed_attempts = 0
    credential.locked_until = None
    member = await db.get(Member, credential.member_id)
    if member is None:
        raise AuthenticationError("Account member no longer exists")
    return member


async def verify_member_password(
    db: AsyncSession,
    *,
    member_id: uuid.UUID,
    password: str,
) -> bool:
    settings = get_settings()
    credential = await credential_for_member(db, member_id)
    now = utcnow()
    if credential is None or not credential.enabled:
        return False
    if credential.locked_until is not None and credential.locked_until > now:
        return False
    if verify_password(password, credential.password_hash):
        credential.failed_attempts = 0
        credential.locked_until = None
        await db.flush()
        return True

    credential.failed_attempts += 1
    if credential.failed_attempts >= settings.auth_max_failed_attempts:
        credential.locked_until = now + timedelta(minutes=settings.auth_lockout_minutes)
        credential.failed_attempts = 0
    await db.flush()
    return False


async def create_session(db: AsyncSession, member_id: uuid.UUID) -> tuple[str, AuthSession]:
    settings = get_settings()
    raw_token = new_secret_token()
    row = AuthSession(
        member_id=member_id,
        token_hash=token_hash(raw_token),
        expires_at=utcnow() + timedelta(hours=settings.auth_session_ttl_hours),
    )
    db.add(row)
    await db.flush()
    return raw_token, row


async def session_member(db: AsyncSession, raw_token: str) -> Member | None:
    now = utcnow()
    session = await db.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == token_hash(raw_token),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
    )
    if session is None:
        return None
    credential = await credential_for_member(db, session.member_id)
    if credential is None or not credential.enabled:
        return None
    return await db.get(Member, session.member_id)


async def revoke_session(db: AsyncSession, raw_token: str) -> None:
    now = utcnow()
    await db.execute(
        update(AuthSession)
        .where(
            AuthSession.token_hash == token_hash(raw_token),
            AuthSession.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )


async def revoke_member_sessions(db: AsyncSession, member_id: uuid.UUID) -> None:
    await db.execute(
        update(AuthSession)
        .where(
            AuthSession.member_id == member_id,
            AuthSession.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )


async def create_credential(
    db: AsyncSession,
    *,
    member_id: uuid.UUID,
    login_name: str,
    password: str,
) -> AuthCredential:
    normalized = normalize_login_name(login_name)
    existing_member = await credential_for_member(db, member_id)
    if existing_member is not None:
        raise ValueError("This member already has a credential")
    existing_login = await db.scalar(
        select(AuthCredential.id).where(AuthCredential.login_name == normalized)
    )
    if existing_login is not None:
        raise ValueError("This login name is already in use")
    row = AuthCredential(
        member_id=member_id,
        login_name=normalized,
        password_hash=hash_password(password),
    )
    db.add(row)
    await db.flush()
    return row


async def create_enrollment(
    db: AsyncSession,
    *,
    member_id: uuid.UUID,
    login_name: str,
    issued_by: uuid.UUID,
) -> tuple[str, EnrollmentToken]:
    settings = get_settings()
    normalized = normalize_login_name(login_name)
    if await credential_for_member(db, member_id) is not None:
        raise ValueError("This member already has a credential")
    if await db.scalar(select(AuthCredential.id).where(AuthCredential.login_name == normalized)):
        raise ValueError("This login name is already in use")

    now = utcnow()
    old_rows = (
        await db.scalars(
            select(EnrollmentToken).where(
                EnrollmentToken.member_id == member_id,
                EnrollmentToken.used_at.is_(None),
                EnrollmentToken.expires_at > now,
            )
        )
    ).all()
    for row in old_rows:
        row.used_at = now

    raw_token = new_secret_token()
    row = EnrollmentToken(
        member_id=member_id,
        login_name=normalized,
        token_hash=token_hash(raw_token),
        issued_by=issued_by,
        expires_at=now + timedelta(minutes=settings.auth_enrollment_ttl_minutes),
    )
    db.add(row)
    await db.flush()
    return raw_token, row


async def consume_enrollment(
    db: AsyncSession,
    *,
    raw_token: str,
    password: str,
) -> Member:
    now = utcnow()
    row = await db.scalar(
        select(EnrollmentToken)
        .where(
            EnrollmentToken.token_hash == token_hash(raw_token),
            EnrollmentToken.used_at.is_(None),
            EnrollmentToken.expires_at > now,
        )
        .with_for_update()
    )
    if row is None:
        raise AuthenticationError("Enrollment token is invalid or expired")
    member = await db.get(Member, row.member_id)
    if member is None:
        raise AuthenticationError("Enrollment member no longer exists")
    await create_credential(
        db,
        member_id=member.id,
        login_name=row.login_name,
        password=password,
    )
    row.used_at = now
    return member
