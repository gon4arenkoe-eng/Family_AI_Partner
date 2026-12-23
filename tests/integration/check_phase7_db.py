import asyncio

from sqlalchemy import text

from app.core.db.session import SessionLocal


async def main():
    expected = {
        "family_state",
        "relationships",
        "family_rituals",
        "responsibility_assignments",
        "family_load_signals",
    }
    async with SessionLocal() as db:
        rows = await db.execute(
            text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema='family_state'"
            )
        )
        actual = {row[0] for row in rows}
        missing = expected - actual
        if missing:
            raise SystemExit(f"Missing Phase 7 tables: {sorted(missing)}")
        revision = await db.scalar(text("SELECT version_num FROM alembic_version"))
        if revision != "0008_phase7":
            raise SystemExit(f"Unexpected migration revision: {revision}")
    print("PHASE7_DB=PASS")


asyncio.run(main())
