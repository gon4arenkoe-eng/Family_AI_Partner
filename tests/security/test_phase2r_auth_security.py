import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.domains.identity.auth import (
    hash_password,
    normalize_login_name,
    token_hash,
    verify_password,
)
from app.domains.identity.service import ActorCredential, resolve_actor


def test_password_hash_is_salted_and_verifiable():
    first = hash_password("correct horse battery staple")
    second = hash_password("correct horse battery staple")
    assert first.startswith("scrypt$")
    assert first != second
    assert verify_password("correct horse battery staple", first)
    assert not verify_password("wrong password value", first)


def test_session_token_hash_does_not_store_raw_token():
    raw = "opaque-session-token-value"
    hashed = token_hash(raw)
    assert raw not in hashed
    assert len(hashed) == 64


@pytest.mark.parametrize("value", ["a", "has space", "slash/name", "back\\name"])
def test_login_name_rejects_ambiguous_values(value):
    with pytest.raises(ValueError):
        normalize_login_name(value)


@pytest.mark.asyncio
async def test_legacy_uuid_header_is_denied_by_default(monkeypatch):
    monkeypatch.setattr(
        "app.domains.identity.service.get_settings",
        lambda: SimpleNamespace(
            app_env="local",
            allow_legacy_actor_header=False,
            auth_jwt_secret="",
            auth_jwt_issuer="issuer",
            auth_jwt_audience="audience",
        ),
    )
    credential = ActorCredential("legacy", str(uuid.uuid4()))
    with pytest.raises(HTTPException) as exc:
        await resolve_actor(SimpleNamespace(), credential)
    assert exc.value.status_code == 401
    assert "disabled" in exc.value.detail.lower()


def test_ui_does_not_impersonate_members_with_actor_uuid():
    text = Path("app/ui/app.js").read_text(encoding="utf-8")
    assert "familyActorId" not in text
    assert "X-Actor-ID" not in text
    assert "confirmed:true" not in text
    assert "confirmation_token" in text


def test_action_execute_contract_has_no_client_confirmation_boolean():
    text = Path("app/domains/action/api.py").read_text(encoding="utf-8")
    assert "confirmed: bool" not in text
    assert '"/actions/{action_id}/confirmation"' in text
    assert "confirmation_token" in text
