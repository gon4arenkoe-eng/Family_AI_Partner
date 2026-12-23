def feedback_calibration(signals: list[float]) -> dict:
    if not signals:
        return {"count": 0, "mean": 0.0, "agreement": 0.0}
    mean = sum(signals) / len(signals)
    agreement = sum(1 for value in signals if value >= 0) / len(signals)
    return {"count": len(signals), "mean": mean, "agreement": agreement}
