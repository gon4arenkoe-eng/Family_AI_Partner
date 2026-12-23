# ADR-0001 — Authentication mechanism

Status: ACCEPTED FOR PHASE 0 BASELINE

## Context

The system requires authentication before authorization/privacy/business logic, unambiguous member/session identity, revocation, service identities, and no LLM authority over identity.

## Decision

Use self-hosted Keycloak as the initial Identity Provider.

Protocol:
- OpenID Connect.
- Authorization Code Flow + PKCE for user clients.
- Short-lived access tokens.
- Refresh token rotation.
- Session revocation supported.
- Service-to-service identities use dedicated confidential clients.
- MFA/WebAuthn/passkeys can be enabled for high-assurance roles.

Deployment target:
- LOCAL/DEV: Docker.
- PROD: isolated deployment in the selected Russian hosting environment.

The application stores Family/Member business identity mappings, not passwords.

## Consequences

Positive:
- authentication logic stays outside AI reasoning;
- standards-based OIDC;
- local/self-hosted deployment;
- revocation and MFA available.

Negative:
- one more infrastructure component;
- operational maintenance is required.

## Rollback

OIDC boundary remains provider-agnostic. Keycloak may later be replaced by another OIDC-compatible provider without changing domain contracts.
