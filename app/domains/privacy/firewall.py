from dataclasses import dataclass

SENSITIVE_INFERENCE_CATEGORIES = frozenset({"health", "finances", "relationship_conflict", "location_pattern", "private_communications"})


@dataclass(frozen=True)
class ContextItem:
    object_ref: str
    owner_id: str
    privacy_domain: str
    content: str
    inference_category: str | None = None


def filter_context(items: list[ContextItem], allowed_domains: set[tuple[str, str]], explicit_inference_consent: set[str] | None = None) -> list[ContextItem]:
    consent = explicit_inference_consent or set()
    visible = [item for item in items if (item.owner_id, item.privacy_domain) in allowed_domains]
    owners_by_sensitive_category: dict[str, set[str]] = {}
    for item in visible:
        if item.inference_category in SENSITIVE_INFERENCE_CATEGORIES:
            owners_by_sensitive_category.setdefault(item.inference_category, set()).add(item.owner_id)
    blocked = {category for category, owners in owners_by_sensitive_category.items() if len(owners) > 1 and category not in consent}
    return [item for item in visible if item.inference_category not in blocked]
