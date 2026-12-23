# D0-04 — Event Registry v0

Naming: `<domain>.<event>.v1`

Mandatory events:

- action.requested.v1
- action.executed.v1
- action.failed.v1
- decision.made.v1
- memory.written.v1
- policy.violation.v1
- risk.assessed.v1
- consent.changed.v1
- emergency_stop.changed.v1
- system.version.changed.v1

Delivery baseline:
- Transactional Outbox for DB mutations.
- At-least-once delivery.
- Consumers must be idempotent.
- Every mutation/event chain carries correlation_id.
