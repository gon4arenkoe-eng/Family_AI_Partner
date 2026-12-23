from collections import defaultdict


def fuse_classified_observations(rows) -> dict:
    """Fuse only reviewed facts; raw device payload is deliberately not read here."""
    buckets: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        if row.status != "classified" or not isinstance(row.classified_payload, dict):
            continue
        for key, value in row.classified_payload.items():
            buckets[str(key)].append(
                {
                    "value": value,
                    "weight": max(0.0, min(1.0, float(row.confidence))),
                    "device_id": str(row.device_id),
                    "observed_at": row.observed_at.isoformat(),
                }
            )
    fused = {}
    for key, values in buckets.items():
        values.sort(key=lambda item: (item["weight"], item["observed_at"]), reverse=True)
        distinct = {repr(item["value"]) for item in values}
        fused[key] = {
            "value": values[0]["value"],
            "confidence": values[0]["weight"] if len(distinct) == 1 else values[0]["weight"] * 0.5,
            "conflict": len(distinct) > 1,
            "sources": [
                {"device_id": item["device_id"], "observed_at": item["observed_at"]} for item in values
            ],
        }
    return {"facts": fused, "raw_included": False, "source_count": len(rows)}
