import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.governance.consent import active_consent
from app.domains.identity.models import PrivacyDomain, VisibilityLevel


async def may_read(db: AsyncSession, actor_id: uuid.UUID, owner_id: uuid.UUID, domain_key: str) -> bool:
    if actor_id == owner_id:
        return True
    domain = await db.scalar(select(PrivacyDomain).where(PrivacyDomain.member_id == owner_id, PrivacyDomain.domain_key == domain_key))
    if domain is None:
        return False
    if domain.visibility_level in {VisibilityLevel.SHARED_FAMILY, VisibilityLevel.PUBLIC_TO_AGENT}:
        return True
    if domain.visibility_level is VisibilityLevel.SHARED_PARTNER:
        return await active_consent(db, owner_id, actor_id, f"read:{domain_key}") is not None
    return await active_consent(db, owner_id, actor_id, f"read:{domain_key}") is not None
