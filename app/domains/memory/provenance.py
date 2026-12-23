from datetime import datetime, timezone

REQUIRED_KEYS = {"source", "timestamp", "confidence", "owner", "scope"}


def validate_provenance(provenance: dict) -> None:
    missing = REQUIRED_KEYS.difference(provenance)
    if missing:
        raise ValueError(f"Missing provenance fields: {', '.join(sorted(missing))}")


def build_provenance(
    *,
    source: str,
    confidence: float,
    owner: str,
    scope: str,
) -> dict:
    return {
        "source": source,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "confidence": confidence,
        "owner": owner,
        "scope": scope,
    }
