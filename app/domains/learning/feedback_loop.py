import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from .error_engine import REQUIRED_QUESTION, assess_error
from .models import ExpectedVsActual, LearningError


async def record_expected_vs_actual(
    db: AsyncSession,
    *,
    owner_id: uuid.UUID,
    capability: str,
    decision_ref: str | None,
    action_ref: str | None,
    expected: dict,
    actual: dict,
) -> tuple[ExpectedVsActual, LearningError | None]:
    assessment = assess_error(expected, actual)
    comparison = ExpectedVsActual(
        owner_id=owner_id,
        capability=capability,
        decision_ref=decision_ref,
        action_ref=action_ref,
        expected_outcome_json=expected,
        actual_outcome_json=actual,
        deviation_score=assessment.deviation_score,
    )
    db.add(comparison)
    await db.flush()

    error = None
    if assessment.significant:
        source_ref = action_ref or decision_ref or str(comparison.id)
        error = LearningError(
            owner_id=owner_id,
            expected_vs_actual_id=comparison.id,
            source_ref=source_ref,
            category=assessment.category,
            root_cause_hypothesis=assessment.root_cause_hypothesis,
            required_question=REQUIRED_QUESTION,
            severity=assessment.deviation_score,
        )
        db.add(error)
        await db.flush()
    return comparison, error
