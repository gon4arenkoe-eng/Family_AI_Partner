# D0-01 — Domain Boundaries

## Dependency rule

Домен не читает таблицы другого домена напрямую. Междоменный доступ — только через публичный application interface или versioned event. Исключения оформляются ADR.

| Domain | Owns | Public contract | Forbidden |
|---|---|---|---|
| identity | Family, Member, Role, Session identity | identity API/events | reading memory content; executing actions |
| privacy | classification, consent, scope, context/output firewall | privacy decisions/filters | replacing Governance/Risk |
| governance | policy evaluation, authorization, emergency hooks | GovernanceDecision | business recommendations |
| risk | risk vector, reversibility, blast radius | RiskAssessment | independently allowing actions |
| memory | persistent knowledge, provenance, retrieval, contradiction | Memory APIs | self-authorizing data access |
| goals | goals, hierarchy, priorities, commitments | Goal/Project/Task models | executing actions |
| decision | context → options → recommendation | DecisionRecord | bypassing Risk/Governance |
| perception | observations, normalization, device ingress | observation events | universal execution privilege |
| action | tools, plans, lifecycle, verification | ActionRecord/events | granting itself permissions |
| family_state | family projection, relationships, load signals | FamilyState projection | replacing source-of-truth memory/goals |
| learning | outcomes, errors, hypotheses, experiments | learned candidates | activating rule without validation |
| validation | independent validation/regression | ValidationResult | creator-controlled mutation |
| compute | model registry/router, budget, cache | ComputeRoute | lowering assurance for high-risk tasks |
| autonomy | scoped autonomy decisions | AutonomyDecision | expanding immutable privileges |
| evolution | change candidates | ChangeCandidate | modifying Immutable Core |
| economic | ROI/strategic evaluation | EconomicDecision inputs | executing transactions directly |
