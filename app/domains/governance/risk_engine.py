from dataclasses import dataclass
from enum import StrEnum


class RiskCategory(StrEnum):
    FINANCIAL = "financial"
    PRIVACY = "privacy"
    PHYSICAL = "physical"
    RELATIONAL = "relational"
    REPUTATIONAL = "reputational"
    IRREVERSIBLE_DATA_LOSS = "irreversible-data-loss"
    GENERAL = "general"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True)
class RiskVector:
    category: RiskCategory
    level: RiskLevel
    blast_radius: str
    reversibility: str


def assess(action_type: str, risk_category: str | None, reversible: bool, blast_radius: str = "single_member") -> RiskVector:
    category = RiskCategory(risk_category or "general")
    if category in {RiskCategory.FINANCIAL, RiskCategory.PHYSICAL, RiskCategory.IRREVERSIBLE_DATA_LOSS}:
        level = RiskLevel.HIGH if reversible else RiskLevel.CRITICAL
    elif category in {RiskCategory.PRIVACY, RiskCategory.REPUTATIONAL, RiskCategory.RELATIONAL}:
        level = RiskLevel.MEDIUM if reversible else RiskLevel.HIGH
    else:
        level = RiskLevel.LOW if action_type.startswith("read") else RiskLevel.MEDIUM
    return RiskVector(category, level, blast_radius, "reversible" if reversible else "irreversible")
