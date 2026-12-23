import asyncio

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db.session import SessionLocal


async def main():
    async with SessionLocal() as db:
        row = (
            await db.execute(
                text(
                    """
                    SELECT id FROM decision.decision_records
                    ORDER BY created_at DESC LIMIT 1
                    """
                )
            )
        ).first()
        if row is None:
            raise SystemExit("NO_DECISION_RECORD_FOR_IMMUTABILITY_TEST")

        try:
            await db.execute(
                text(
                    """
                    UPDATE decision.decision_records
                    SET reasoning_summary='tampered'
                    WHERE id=:id
                    """
                ),
                {"id": row[0]},
            )
            await db.commit()
        except DBAPIError:
            await db.rollback()
            print("IMMUTABILITY_NEGATIVE_TEST=PASS")
            return

    raise SystemExit("DECISION_RECORD_MUTATION_WAS_NOT_BLOCKED")


asyncio.run(main())
