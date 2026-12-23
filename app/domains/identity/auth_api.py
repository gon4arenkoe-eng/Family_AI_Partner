from __future__ import annotations

import hmac
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import get_settings
from app.core.db.session import get_db

from .auth import (
    AuthenticationError,
    authenticate,
    consume_enrollment,
    create_credential,
    create_enrollment,
    create_session,
    credential_for_member,
    hash_password,
    revoke_member_sessions,
    revoke_session,
    verify_member_password,
)
from .models import AuthCredential, Member, Role
from .service import ActorCredential, ActorHeader, require_owner, resolve_actor

router = APIRouter(prefix="/auth", tags=["authentication"])
Db = Annotated[AsyncSession, Depends(get_db)]


class BootstrapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    setup_token: str = Field(min_length=16, max_length=512)
    login_name: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=10, max_length=256)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    login_name: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=10, max_length=256)


class EnrollmentIssueRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    member_id: uuid.UUID
    login_name: str = Field(min_length=3, max_length=80)


class EnrollmentConsumeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=32, max_length=512)
    password: str = Field(min_length=10, max_length=256)


class PasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=10, max_length=256)
    new_password: str = Field(min_length=10, max_length=256)


def _display_name(member: Member) -> str:
    profile = member.profile if isinstance(member.profile, dict) else {}
    value = str(profile.get("display_name") or "").strip()
    return value or member.role.value


def _set_session_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=raw_token,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="strict",
        max_age=settings.auth_session_ttl_hours * 3600,
        path="/",
    )


async def _bootstrap_required(db: AsyncSession) -> bool:
    count = await db.scalar(select(func.count()).select_from(AuthCredential))
    return int(count or 0) == 0


@router.get("/status")
async def auth_status(
    db: Db,
    response: Response,
    actor_header: ActorHeader = None,
):
    bootstrap_required = await _bootstrap_required(db)
    if actor_header is None:
        return {"authenticated": False, "bootstrap_required": bootstrap_required}
    try:
        actor = await resolve_actor(db, actor_header)
    except HTTPException as exc:
        if exc.status_code != 401:
            raise
        response.delete_cookie(get_settings().auth_cookie_name, path="/")
        return {"authenticated": False, "bootstrap_required": bootstrap_required}

    member = await db.get(Member, actor.id)
    credential = await credential_for_member(db, actor.id)
    return {
        "authenticated": True,
        "bootstrap_required": bootstrap_required,
        "actor": {
            "id": str(actor.id),
            "family_id": str(actor.family_id),
            "role": actor.role.value,
            "display_name": _display_name(member),
            "login_name": credential.login_name if credential else None,
        },
    }


@router.post("/bootstrap", status_code=201)
async def bootstrap(
    body: BootstrapRequest,
    db: Db,
    response: Response,
):
    settings = get_settings()
    if len(settings.auth_bootstrap_token) < 32:
        raise HTTPException(status_code=503, detail="Bootstrap authentication is not configured")
    if not hmac.compare_digest(body.setup_token, settings.auth_bootstrap_token):
        raise HTTPException(status_code=403, detail="Invalid setup token")
    if not await _bootstrap_required(db):
        raise HTTPException(status_code=409, detail="Authentication has already been bootstrapped")

    owners = (
        await db.scalars(select(Member).where(Member.role == Role.OWNER).order_by(Member.created_at))
    ).all()
    if len(owners) != 1:
        raise HTTPException(status_code=409, detail="Bootstrap requires exactly one family owner")

    owner = owners[0]
    try:
        await create_credential(
            db,
            member_id=owner.id,
            login_name=body.login_name,
            password=body.password,
        )
        raw_session, session = await create_session(db, owner.id)
        await db.commit()
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    _set_session_cookie(response, raw_session)
    return {
        "authenticated": True,
        "actor": {
            "id": str(owner.id),
            "family_id": str(owner.family_id),
            "role": owner.role.value,
            "display_name": _display_name(owner),
            "login_name": body.login_name.strip().casefold(),
        },
        "session_expires_at": session.expires_at.isoformat(),
    }


@router.post("/login")
async def login(
    body: LoginRequest,
    db: Db,
    response: Response,
):
    try:
        member = await authenticate(
            db,
            login_name=body.login_name,
            password=body.password,
        )
        raw_session, session = await create_session(db, member.id)
        await db.commit()
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    _set_session_cookie(response, raw_session)
    credential = await credential_for_member(db, member.id)
    return {
        "authenticated": True,
        "actor": {
            "id": str(member.id),
            "family_id": str(member.family_id),
            "role": member.role.value,
            "display_name": _display_name(member),
            "login_name": credential.login_name if credential else None,
        },
        "session_expires_at": session.expires_at.isoformat(),
    }


@router.post("/token")
async def token_login(
    body: LoginRequest,
    db: Db,
):
    """Issue an opaque bearer session for native clients such as the voice runtime."""
    try:
        member = await authenticate(
            db,
            login_name=body.login_name,
            password=body.password,
        )
        raw_session, session = await create_session(db, member.id)
        await db.commit()
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    return {
        "access_token": raw_session,
        "token_type": "bearer",
        "expires_at": session.expires_at.isoformat(),
        "member_id": str(member.id),
    }


@router.post("/logout", status_code=204)
async def logout(
    db: Db,
    response: Response,
    actor_header: ActorHeader = None,
):
    if isinstance(actor_header, ActorCredential) and actor_header.source in {"cookie", "bearer"}:
        await revoke_session(db, actor_header.value)
        await db.commit()
    response.delete_cookie(get_settings().auth_cookie_name, path="/")


@router.post("/enrollments", status_code=201)
async def issue_enrollment(
    body: EnrollmentIssueRequest,
    db: Db,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    require_owner(actor)
    member = await db.get(Member, body.member_id)
    if member is None or member.family_id != actor.family_id:
        raise HTTPException(status_code=404, detail="Family member not found")
    try:
        raw_token, enrollment = await create_enrollment(
            db,
            member_id=member.id,
            login_name=body.login_name,
            issued_by=actor.id,
        )
        await db.commit()
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "member_id": str(member.id),
        "login_name": enrollment.login_name,
        "enrollment_token": raw_token,
        "expires_at": enrollment.expires_at.isoformat(),
    }


@router.post("/enroll", status_code=201)
async def enroll(
    body: EnrollmentConsumeRequest,
    db: Db,
    response: Response,
):
    try:
        member = await consume_enrollment(
            db,
            raw_token=body.token,
            password=body.password,
        )
        raw_session, session = await create_session(db, member.id)
        await db.commit()
    except (AuthenticationError, ValueError) as exc:
        await db.rollback()
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    _set_session_cookie(response, raw_session)
    credential = await credential_for_member(db, member.id)
    return {
        "authenticated": True,
        "actor": {
            "id": str(member.id),
            "family_id": str(member.family_id),
            "role": member.role.value,
            "display_name": _display_name(member),
            "login_name": credential.login_name if credential else None,
        },
        "session_expires_at": session.expires_at.isoformat(),
    }


@router.post("/password")
async def change_password(
    body: PasswordChangeRequest,
    db: Db,
    response: Response,
    actor_header: ActorHeader = None,
):
    actor = await resolve_actor(db, actor_header)
    if not await verify_member_password(
        db,
        member_id=actor.id,
        password=body.current_password,
    ):
        await db.commit()
        raise HTTPException(status_code=403, detail="Current password is incorrect")

    credential = await credential_for_member(db, actor.id)
    if credential is None:
        raise HTTPException(status_code=409, detail="No password credential exists")
    credential.password_hash = hash_password(body.new_password)
    await revoke_member_sessions(db, actor.id)
    await db.commit()
    response.delete_cookie(get_settings().auth_cookie_name, path="/")
    return {"status": "password_changed", "reauthentication_required": True}
