import asyncio
import uuid

from sqlalchemy import delete

from app.core.db.session import SessionLocal
from app.domains.governance.models import Consent, Permission
from app.domains.identity.models import Family, Member, PrivacyDomain, Role, VisibilityLevel

FAMILY=uuid.UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
OWNER=uuid.UUID("11111111-1111-1111-1111-111111111111")
ADULT=uuid.UUID("22222222-2222-2222-2222-222222222222")
TEEN=uuid.UUID("33333333-3333-3333-3333-333333333333")
CHILD=uuid.UUID("44444444-4444-4444-4444-444444444444")
GUEST=uuid.UUID("55555555-5555-5555-5555-555555555555")

async def main():
    async with SessionLocal() as db:
        for model in (Consent, Permission, PrivacyDomain, Member, Family):
            await db.execute(delete(model))
        db.add(Family(id=FAMILY))
        members=[(OWNER,Role.OWNER),(ADULT,Role.ADULT),(TEEN,Role.TEEN),(CHILD,Role.CHILD),(GUEST,Role.GUEST)]
        for mid, role in members:
            db.add(Member(id=mid,family_id=FAMILY,role=role,profile={"synthetic": True, "label": role.value}))
        await db.flush()
        for mid,_ in members:
            db.add(PrivacyDomain(member_id=mid,domain_key="general",visibility_level=VisibilityLevel.SHARED_FAMILY))
        db.add(PrivacyDomain(member_id=ADULT,domain_key="private_notes",visibility_level=VisibilityLevel.PRIVATE))
        for mid,_ in members:
            db.add(Permission(member_id=mid, capability="read", scope="general", granted_by=OWNER))
        db.add(Permission(member_id=OWNER, capability="read", scope="private_notes", granted_by=OWNER))
        db.add(Permission(member_id=OWNER, capability="governance.evaluate", scope="*", granted_by=OWNER))
        db.add(Permission(member_id=CHILD, capability="financial", scope="allowance", granted_by=OWNER))
        await db.commit()

asyncio.run(main())
