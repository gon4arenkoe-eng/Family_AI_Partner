from datetime import datetime, timezone


def normalize_temporal_context(context: dict) -> dict:
    return {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "effective_from": context.get("effective_from"),
        "deadline": context.get("deadline"),
        "sequence": context.get("sequence", []),
    }
