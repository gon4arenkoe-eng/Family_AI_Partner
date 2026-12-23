import json
from pathlib import Path

from .models import (
    ActionRecord,
    AuditEntry,
    DecisionRecord,
    GovernanceDecision,
    MemoryObject,
    RiskAssessment,
)

MODELS = [
    MemoryObject,
    DecisionRecord,
    RiskAssessment,
    GovernanceDecision,
    ActionRecord,
    AuditEntry,
]


def main() -> None:
    out = Path(__file__).parent / "jsonschema"
    out.mkdir(parents=True, exist_ok=True)

    for model in MODELS:
        (out / f"{model.__name__}.schema.json").write_text(
            json.dumps(
                model.model_json_schema(),
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
