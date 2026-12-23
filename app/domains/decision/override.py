from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import DecisionOverride, UserExpertiseModel


async def record_override(
    db: AsyncSession,
    *,
    decision_id,
    member_id,
    original_recommendation: str,
    user_choice: str,
    reason: str,
    domain: str,
) -> DecisionOverride:
    override = DecisionOverride(
        decision_id=decision_id,
        member_id=member_id,
        original_recommendation=original_recommendation,
        user_choice=user_choice,
        reason=reason,
        actual_outcome_json={},
    )
    db.add(override)

    expertise = await db.scalar(
        select(UserExpertiseModel).where(
            UserExpertiseModel.member_id == member_id,
            UserExpertiseModel.domain == domain,
        )
    )
    if expertise is None:
        expertise = UserExpertiseModel(
            member_id=member_id,
            domain=domain,
            expertise_level=0.5,
            updated_from_overrides_count=1,
        )
        db.add(expertise)
    else:
        expertise.updated_from_overrides_count += 1

    return override
