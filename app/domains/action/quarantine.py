def should_quarantine(*, expected: dict, actual: dict) -> bool:
    return bool(actual.get("anomaly")) or actual.get("verified") is False or (
        expected.get("operation") != actual.get("operation")
    )
