CREATE SCHEMA IF NOT EXISTS core_immutable;
CREATE SCHEMA IF NOT EXISTS identity;
CREATE SCHEMA IF NOT EXISTS privacy;
CREATE SCHEMA IF NOT EXISTS governance;
CREATE SCHEMA IF NOT EXISTS audit;
CREATE SCHEMA IF NOT EXISTS platform;

CREATE TABLE IF NOT EXISTS platform.system_versions (
    id uuid PRIMARY KEY,
    component text NOT NULL,
    version text NOT NULL,
    changelog text,
    rollback_target text,
    applied_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(component, version)
);

CREATE TABLE IF NOT EXISTS platform.events_outbox (
    event_id uuid PRIMARY KEY,
    event_type text NOT NULL,
    schema_version integer NOT NULL,
    payload jsonb NOT NULL,
    status text NOT NULL,
    correlation_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS platform.idempotency_keys (
    id uuid PRIMARY KEY,
    actor_id uuid,
    scope text NOT NULL,
    key text NOT NULL,
    request_hash text NOT NULL,
    response jsonb,
    expires_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(actor_id, scope, key)
);

CREATE TABLE IF NOT EXISTS identity.families (
    id uuid PRIMARY KEY,
    name text NOT NULL,
    status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS identity.members (
    id uuid PRIMARY KEY,
    family_id uuid NOT NULL REFERENCES identity.families(id),
    identity_id text NOT NULL UNIQUE,
    display_name text NOT NULL,
    role text NOT NULL CHECK (role IN ('owner','adult','teen','child','guest')),
    status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS privacy.consents (
    id uuid PRIMARY KEY,
    grantor_member_id uuid NOT NULL REFERENCES identity.members(id),
    recipient_member_id uuid NOT NULL REFERENCES identity.members(id),
    resource_type text NOT NULL,
    resource_id text NOT NULL,
    action text NOT NULL,
    scope text,
    purpose text,
    valid_from timestamptz NOT NULL DEFAULT now(),
    valid_until timestamptz,
    revocable boolean NOT NULL DEFAULT true,
    revoked_at timestamptz,
    status text NOT NULL
);

CREATE TABLE IF NOT EXISTS privacy.permissions (
    id uuid PRIMARY KEY,
    subject_member_id uuid NOT NULL REFERENCES identity.members(id),
    resource_type text NOT NULL,
    resource_id text,
    action text NOT NULL,
    scope text,
    purpose text,
    conditions_json jsonb,
    valid_from timestamptz NOT NULL DEFAULT now(),
    valid_until timestamptz,
    consent_required boolean NOT NULL DEFAULT false,
    delegatable boolean NOT NULL DEFAULT false,
    revocable boolean NOT NULL DEFAULT true,
    granted_by uuid REFERENCES identity.members(id),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS governance.risk_assessments (
    id uuid PRIMARY KEY,
    action_ref text,
    decision_ref text,
    risk_categories jsonb NOT NULL,
    probability numeric,
    impact numeric,
    irreversibility numeric,
    financial_exposure numeric,
    family_impact numeric,
    uncertainty numeric,
    blast_radius text,
    risk_level text NOT NULL CHECK (risk_level IN ('low','medium','high','critical')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS governance.governance_decisions (
    id uuid PRIMARY KEY,
    action_ref text NOT NULL,
    actor_id uuid,
    decision text NOT NULL CHECK (decision IN ('allow','deny','require_confirmation')),
    policy_refs jsonb,
    risk_ref uuid REFERENCES governance.risk_assessments(id),
    consent_refs jsonb,
    permission_refs jsonb,
    reason_codes jsonb,
    confirmation_strength text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS core_immutable.emergency_stops (
    id uuid PRIMARY KEY,
    triggered_by uuid,
    scope text NOT NULL,
    active boolean NOT NULL,
    triggered_at timestamptz NOT NULL DEFAULT now(),
    released_at timestamptz
);

CREATE TABLE IF NOT EXISTS audit.audit_log (
    id uuid PRIMARY KEY,
    correlation_id uuid NOT NULL,
    timestamp timestamptz NOT NULL DEFAULT now(),
    actor_id uuid,
    action_type text NOT NULL,
    entity_ref text,
    input_hash text,
    policy_refs jsonb,
    risk_ref text,
    decision_ref text,
    result_summary jsonb,
    previous_hash text,
    record_hash text NOT NULL
);
