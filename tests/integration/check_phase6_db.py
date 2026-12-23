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
                    WHERE table_schema='action'
                    """
                )
            )
        ).scalars().all()

    expected = {
        "tools",
        "action_plans",
        "action_records",
        "action_effects",
        "action_quarantine",
        "autonomous_action_budget",
        "devices",
    }
    if not expected.issubset(set(tables)):
        raise SystemExit(f"PHASE6_SCHEMA_FAIL {set(tables)}")
    print("PHASE6_SCHEMA=PASS")


asyncio.run(main())
