# D0-05 — Immutable Core Manifest

Protected boundaries:

1. Emergency Stop
2. Root Governance
3. Audit Integrity
4. Rollback Mechanism
5. Identity / Authentication Boundary
6. Permission / Authorization Boundary
7. Privacy Boundary
8. Independent Validator Boundary

## Technical enforcement target

PostgreSQL roles:

- app_runtime
- governance_runtime
- audit_writer
- validator_runtime
- release_admin

Rules:

- `app_runtime` MUST NOT UPDATE/DELETE `core_immutable.*`.
- evolution runtime MUST NOT have DDL or role-management rights.
- audit writer is INSERT-only for critical audit records.
- release_admin is human-controlled.
