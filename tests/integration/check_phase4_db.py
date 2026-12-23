import asyncio

from sqlalchemy import text

from app.core.db.session import SessionLocal


async def main():
    async with SessionLocal() as db:
        tables = (
            await db.execute(
                text(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema='goals'
                    """
                )
            )
        ).scalars().all()

    expected = {"goals", "projects", "tasks", "commitments"}
    if not expected.issubset(set(tables)):
        raise SystemExit(f"PHASE4_SCHEMA_FAIL {set(tables)}")
    print("PHASE4_SCHEMA=PASS")


asyncio.run(main())
