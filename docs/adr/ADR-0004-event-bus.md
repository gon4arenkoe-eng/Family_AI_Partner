# ADR-0004 — Initial Event Bus

Status: ACCEPTED FOR PHASE 1 BASELINE

Decision:
Use Redis Streams + PostgreSQL Transactional Outbox for the initial modular-monolith deployment.

Rationale:
- Redis is already part of the baseline stack;
- lower operational complexity than Kafka;
- supports workers and consumer groups;
- outbox preserves reliable publication semantics.

Migration path:
NATS/Kafka only after measured scale/operational need.
