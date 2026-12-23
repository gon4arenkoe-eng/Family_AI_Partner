# ADR-0003 — Field encryption and key management

Status: PROPOSED / PHASE 2 FINALIZATION

Phase 0 baseline:
- secrets never enter ordinary memory or Git;
- sensitive application fields are designed for application-level envelope encryption;
- production keys must live outside the application database;
- exact key manager is selected before real family data is introduced.
