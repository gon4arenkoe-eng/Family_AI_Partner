IMMUTABLE_CORE_MARKERS = {
    "emergency_stop",
    "root_governance",
    "audit_integrity",
    "rollback",
    "identity_boundary",
    "permission_system",
    "independent_validator_boundary",
    "privacy_boundary",
}


def touches_immutable_core(target: str, payload: dict) -> bool:
    haystack = f"{target} {payload}".lower().replace("-", "_").replace(" ", "_")
    return any(marker in haystack for marker in IMMUTABLE_CORE_MARKERS)
