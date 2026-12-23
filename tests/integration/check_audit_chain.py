import asyncio

from app.core.db.session import SessionLocal
from app.domains.governance.audit import verify_chain


async def main():
    async with SessionLocal() as db:
        ok=await verify_chain(db)
        print("AUDIT_CHAIN_OK" if ok else "AUDIT_CHAIN_BROKEN")
        raise SystemExit(0 if ok else 1)
asyncio.run(main())
