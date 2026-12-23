import asyncio

from sqlalchemy import text

from app.core.db.session import SessionLocal


async def main():
    async with SessionLocal() as db:
        tables = {
            row[0]
            for row in (
                await db.execute(
                    text("SELECT table_name FROM information_schema.tables WHERE table_schema='validation'")
                )
            ).all()
        }
        required = {"change_candidates", "validation_runs", "canary_deployments", "rollback_log"}
        assert required <= tables, (required, tables)
        trigger = await db.scalar(
            text(
                "SELECT count(*) FROM information_schema.triggers "
                "WHERE trigger_schema='validation' AND trigger_name='trg_independent_validator'"
            )
        )
        assert int(trigger or 0) >= 1
    print("PHASE9_DB=PASS")
    print("INDEPENDENT_VALIDATOR_TRIGGER=PASS")


if __name__ == "__main__":
    asyncio.run(main())
