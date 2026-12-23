from app.domains.identity.models import Role

from .models import GovernanceEffect
from .risk_engine import RiskLevel


def decide(role: Role, action_type: str, risk_level: RiskLevel, has_permission: bool, has_consent: bool | None) -> tuple[GovernanceEffect, list[str], str]:
    if not has_permission:
        return GovernanceEffect.DENY, ["default-deny:no-permission"], "technical permission missing"
    if has_consent is False:
        return GovernanceEffect.DENY, ["privacy:consent-required"], "data subject consent missing"
    if role in {Role.CHILD, Role.TEEN} and action_type in {"financial", "external_communication", "delete_data"}:
        return GovernanceEffect.REQUIRE_CONFIRMATION, ["child-safety:parental-confirmation"], "minor requires guardian confirmation"
    if risk_level in {RiskLevel.HIGH, RiskLevel.CRITICAL}:
        return GovernanceEffect.REQUIRE_CONFIRMATION, ["risk:high-confirmation"], "risk level requires confirmation"
    return GovernanceEffect.ALLOW, ["baseline:authorized"], "permission and applicable consent satisfied"
