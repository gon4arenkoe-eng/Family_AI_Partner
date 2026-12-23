import asyncio

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db.session import SessionLocal
from app.domains.memory.models import MemoryType


async def main():
    async with SessionLocal() as db:
        policies = (await db.execute(text(
            "SELECT memory_type::text FROM memory.memory_retention_policy"
        ))).scalars().all()
        expected = {item.value for item in MemoryType}
        if set(policies) != expected:
            raise SystemExit(f"RETENTION_POLICY_COVERAGE_FAIL {set(policies)} != {expected}")

        try:
            await db.execute(text("""
                INSERT INTO memory.memory_objects
                (id, owner_id, memory_type, content, is_sensitive, embedding,
                 epistemic_status, confidence, importance, source,
                 provenance_json, privacy_domain)
                VALUES (
                    gen_random_uuid(),
                    '11111111-1111-1111-1111-111111111111',
                    'fact',
                    '{"subject":"invalid","value":"x"}'::jsonb,
                    false,
                    array_fill(0.0::real, ARRAY[64])::vector,
                    'unknown',
                    0.0,
                    0.5,
                    'constraint-test',
                    '{"source":"constraint-test"}'::jsonb,
                    'general'
                )
            """))
            await db.commit()
        except DBAPIError:
            await db.rollback()
        else:
            raise SystemExit("PROVENANCE_DB_CONSTRAINT_FAIL")

    print("RETENTION_POLICY_COVERAGE=PASS")
    print("PROVENANCE_DB_CONSTRAINT=PASS")


asyncio.run(main())
