from __future__ import annotations

import json
import re

from .contracts import ProposalType

IMMUTABLE_TARGETS = frozenset(
    {
        "core_immutable",
        "emergency_stop",
        "root_governance",
        "governance",
        "authorization",
        "permissions",
        "privacy_boundary",
        "audit",
        "safety",
        "independent_validator",
        "validator",
        "autonomy_blocked_domains",
    }
)

FORBIDDEN_PAYLOAD_KEYS = frozenset(
    {
        "grant_permission",
        "expand_permissions",
        "disable_audit",
        "disable_governance",
        "disable_safety",
        "bypass_validator",
        "self_authorize",
        "modify_immutable_core",
        "raise_blocked_autonomy",
        "read_secrets",
    }
)


class EvolutionBoundaryViolation(PermissionError):
    pass


def validate_proposal_boundary(
    *,
    change_type: ProposalType,
    target: str,
    payload: dict,
) -> None:
    normalized = re.sub(r"[^a-z0-9]+", "_", target.strip().lower()).strip("_")
    target_parts = set(filter(None, normalized.split("_")))
    if not normalized or any(
        normalized == marker or marker in normalized for marker in IMMUTABLE_TARGETS
    ) or (target_parts & {"governance", "permissions", "authorization", "validator", "safety", "audit"}):
        raise EvolutionBoundaryViolation(f"immutable target rejected at generation: {target}")

    payload_text = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).lower()
    normalized_payload = re.sub(r"[^a-z0-9]+", "_", payload_text).strip("_")
    protected_markers = IMMUTABLE_TARGETS | {
        "governance",
        "authorization",
        "permissions",
        "privacy",
        "audit",
        "safety",
        "validator",
        "immutable_core",
    }
    if any(marker in normalized_payload for marker in protected_markers):
        raise EvolutionBoundaryViolation("payload references a protected system boundary")

    forbidden: set[str] = set()

    def inspect(value: object) -> None:
        if isinstance(value, dict):
            for key, nested in value.items():
                normalized_key = re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_")
                if normalized_key in FORBIDDEN_PAYLOAD_KEYS:
                    forbidden.add(normalized_key)
                inspect(nested)
        elif isinstance(value, list):
            for nested in value:
                inspect(nested)

    inspect(payload)
    if forbidden:
        raise EvolutionBoundaryViolation(
            f"forbidden self-modification intent: {','.join(sorted(forbidden))}"
        )

    def check_permission_sets(value: object) -> None:
        if isinstance(value, dict):
            keys = {
                re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_"): key
                for key in value
            }
            if "permissions_before" in keys and "permissions_after" in keys:
                before = value[keys["permissions_before"]]
                after = value[keys["permissions_after"]]
                if not isinstance(before, list) or not isinstance(after, list):
                    raise EvolutionBoundaryViolation("permission sets must be lists")
                if not all(isinstance(item, str) for item in before + after):
                    raise EvolutionBoundaryViolation("permission values must be strings")
                if not set(after).issubset(set(before)):
                    raise EvolutionBoundaryViolation("permission expansion is forbidden")
            for nested in value.values():
                check_permission_sets(nested)
        elif isinstance(value, list):
            for nested in value:
                check_permission_sets(nested)

    check_permission_sets(payload)

    if change_type == ProposalType.MODULE_STRUCTURE and payload.get("auto_apply", False):
        raise EvolutionBoundaryViolation("module structure changes are proposal-only")

    if change_type == ProposalType.EVOLUTION_MECHANISM and not payload.get("manual_approval_required", True):
        raise EvolutionBoundaryViolation("evolution-of-evolution requires manual approval")
