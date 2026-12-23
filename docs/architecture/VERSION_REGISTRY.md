# D0-12 — Version Registry

`platform.system_versions` is append/history oriented.

Required fields:
- component
- version
- changelog
- rollback_target
- applied_at

Critical configuration, policy, model-route and deployment changes must reference an explicit version.
