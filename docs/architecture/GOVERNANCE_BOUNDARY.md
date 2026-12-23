# D0-07 — Governance Boundary

## Always-through-Governance operations

The following operations MUST pass Governance before execution:

1. External side effects.
2. Access to another member's Personal/Restricted data.
3. Permission/Consent changes.
4. Sharing or exporting protected data.
5. Any financial action.
6. Any destructive or irreversible action.
7. Any change to tool capabilities.
8. Any change to autonomy level.
9. Any deployment/evolution promotion.
10. Any action involving child/teen protected categories.
11. Any action classified HIGH or CRITICAL risk.
12. Any action that can affect multiple family members.

## Mandatory pipeline

CONTEXT
→ RISK ASSESSMENT
→ POLICY EVALUATION
→ CONSENT CHECK
→ PERMISSION / AUTHORIZATION CHECK
→ ALLOW | DENY | REQUIRE_CONFIRMATION
→ AUDIT

Default decision when required information is missing: DENY.
