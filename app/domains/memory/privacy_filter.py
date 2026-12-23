import uuid

from sqlalchemy import and_, exists, or_, select
from sqlalchemy.sql.elements import ColumnElement

from app.domains.governance.models import Consent
from app.domains.identity.models import Member, PrivacyDomain, VisibilityLevel

from .models import MemoryObject


def privacy_clause(
    *,
    actor_id: uuid.UUID,
    actor_family_id: uuid.UUID,
) -> ColumnElement[bool]:
    shared_domain = exists(
        select(1)
        .select_from(PrivacyDomain)
        .join(Member, Member.id == PrivacyDomain.member_id)
        .where(
            PrivacyDomain.member_id == MemoryObject.owner_id,
            PrivacyDomain.domain_key == MemoryObject.privacy_domain,
            Member.family_id == actor_family_id,
            PrivacyDomain.visibility_level.in_(
                [VisibilityLevel.SHARED_FAMILY, VisibilityLevel.PUBLIC_TO_AGENT]
            ),
        )
    )

    explicit_consent = exists(
        select(1).where(
            Consent.subject_member_id == MemoryObject.owner_id,
            Consent.granted_to == actor_id,
            Consent.scope
            == ("read:" + MemoryObject.privacy_domain),
            Consent.revoked_at.is_(None),
            or_(Consent.expires_at.is_(None), Consent.expires_at > MemoryObject.created_at),
        )
    )

    return or_(
        MemoryObject.owner_id == actor_id,
        shared_domain,
        and_(MemoryObject.owner_id != actor_id, explicit_consent),
    )
