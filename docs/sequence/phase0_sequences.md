# D0-09 — Sequence Diagrams

## Privacy access

```mermaid
sequenceDiagram
    participant U as User
    participant I as Identity
    participant P as Privacy
    participant R as Risk
    participant G as Governance
    participant M as Model
    participant A as Audit
    U->>I: Request
    I->>P: Authenticated actor + target/resource
    P->>R: Authorized minimum context proposal
    R->>G: RiskAssessment
    G-->>P: ALLOW / DENY / CONFIRM
    alt ALLOW
      P->>M: Minimum necessary context
      M-->>P: Candidate output
      P-->>U: Filtered response
    else DENY
      P-->>U: Minimal denial
    end
    P->>A: Audit decision metadata
```

## Action

```mermaid
flowchart LR
PLAN --> VALIDATE --> PRECONDITIONS --> AUTHORIZE --> EXECUTE --> VERIFY --> RESULT
```

## Emergency stop

```mermaid
flowchart TD
TRIGGER --> FREEZE[Stop execution/evolution/deployment]
FREEZE --> PRESERVE[Preserve state and audit]
PRESERVE --> RELEASE[Human-authorized release]
```
