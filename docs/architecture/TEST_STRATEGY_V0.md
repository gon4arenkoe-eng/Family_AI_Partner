# D0-11 — Test Strategy v0

Required levels:

1. Unit — engine/policy/state logic in isolation.
2. Contract — Pydantic, JSON Schema, OpenAPI, event compatibility.
3. Integration — API + PostgreSQL + Redis/Event Bus + outbox/workers.
4. Simulation — Decision/Risk/Governance/Action without destructive side effects.
5. Security — permission bypass, privacy/inference leakage, secrets, tool abuse.
6. Regression — known critical scenarios remain stable.
7. Chaos — later phases where provider/worker/DB/event failures are relevant.
8. Backup/Restore — actual restoration, not configuration-only.
9. Idempotency — duplicate request/event must not duplicate effect.

Phase 0 automated checks cover repository presence, domain contracts, event schema, OpenAPI validity, protected boundary declarations and negative permission assumptions.
