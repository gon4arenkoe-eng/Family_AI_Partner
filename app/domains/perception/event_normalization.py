from .observation import Observation


def normalize_event(*, source: str, event_type: str, payload: dict) -> Observation:
    return Observation(
        source=source,
        modality="text",
        payload={"event_type": event_type, "data": payload},
        confidence=1.0,
    )
