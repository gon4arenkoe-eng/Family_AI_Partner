# ADR-0002 — PostgreSQL Row Level Security

Status: PROPOSED / PHASE 2 FINALIZATION

Decision for Phase 0:
- Application authorization remains mandatory.
- PostgreSQL RLS is planned as defense-in-depth for privacy-sensitive tables.
- Exact production policies are finalized during Phase 2, after identity/session propagation is implemented.
- RLS MUST NOT be treated as a replacement for Privacy/Governance.
