def anomaly_score(signals: dict[str, float]) -> float:
    if not signals:
        return 0.0
    return min(1.0, sum(max(0.0, min(1.0, value)) for value in signals.values()) / len(signals))
