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
                    WHERE table_schema='decision'
                    """
                )
            )
        ).scalars().all()

        trigger_count = (
            await db.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM pg_trigger t
                    JOIN pg_class c ON c.oid=t.tgrelid
                    JOIN pg_namespace n ON n.oid=c.relnamespace
                    WHERE n.nspname='decision'
                      AND c.relname='decision_records'
                      AND t.tgname='decision_records_immutable'
                      AND NOT t.tgisinternal
                    """
                )
            )
        ).scalar_one()

    expected = {
        "decision_records",
        "unknowns",
        "decision_overrides",
        "user_expertise_model",
        "attention_queue",
        "session_state",
    }
    if not expected.issubset(set(tables)):
        raise SystemExit(f"PHASE5_SCHEMA_FAIL {set(tables)}")
    if trigger_count != 1:
        raise SystemExit("PHASE5_IMMUTABLE_TRIGGER_FAIL")
    print("PHASE5_SCHEMA=PASS")
    print("DECISION_RECORD_IMMUTABLE=PASS")


asyncio.run(main())
