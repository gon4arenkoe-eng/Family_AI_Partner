from datetime import datetime, timezone

from .models import Commitment, CommitmentStatus


def commitment_state(commitment: Commitment, now: datetime | None = None) -> str:
    if commitment.status != CommitmentStatus.OPEN.value:
        return commitment.status
    if commitment.due_at is None:
        return commitment.status
    now = now or datetime.now(timezone.utc)
    due = commitment.due_at
    if due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)
    if due < now:
        return CommitmentStatus.BROKEN.value
    return commitment.status
