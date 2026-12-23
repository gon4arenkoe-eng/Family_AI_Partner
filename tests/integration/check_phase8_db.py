import asyncio

from sqlalchemy import text

from app.core.db.session import SessionLocal


async def main():
    expected = {
        "expected_vs_actual",
        "errors",
        "hypotheses",
        "experiments",
        "learned_rules",
        "rule_transitions",
        "feedback_signals",
        "metric_observations",
    }
    async with SessionLocal() as db:
        rows = (await db.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema='learning'"))).scalars().all()
        missing = expected - set(rows)
        if missing:
            raise SystemExit(f"Missing learning tables: {sorted(missing)}")
        trigger = await db.scalar(text("SELECT count(*) FROM pg_trigger WHERE tgname='trg_learning_rule_transition' AND NOT tgisinternal"))
        if int(trigger or 0) != 1:
            raise SystemExit("Rule lifecycle DB trigger missing")
    print("PHASE8_DB=PASS")
    print("RULE_TRANSITION_TRIGGER=PASS")


asyncio.run(main())
