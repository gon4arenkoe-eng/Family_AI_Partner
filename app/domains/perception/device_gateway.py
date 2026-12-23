from .event_normalization import normalize_event


class DeviceGateway:
    def ingest(self, *, adapter_name: str, event_type: str, payload: dict):
        return normalize_event(
            source=adapter_name,
            event_type=event_type,
            payload=payload,
        )
