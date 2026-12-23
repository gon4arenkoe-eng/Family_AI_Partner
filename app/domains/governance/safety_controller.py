from app.domains.identity.models import Role

PARENTAL_CONFIRMATION_ACTIONS = frozenset({"financial", "external_communication", "delete_data", "share_sensitive_data"})


def requires_parental_confirmation(role: Role, action_type: str) -> bool:
    return role in {Role.CHILD, Role.TEEN} and action_type in PARENTAL_CONFIRMATION_ACTIONS
