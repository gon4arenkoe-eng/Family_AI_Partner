# ADR-0005 — Background workers

Status: ACCEPTED FOR PHASE 1 BASELINE

Decision:
Use Python worker processes consuming Redis Streams.

Do not introduce Celery initially. Keep worker contract application-owned and transport-adapted so a different worker framework can be adopted later.
