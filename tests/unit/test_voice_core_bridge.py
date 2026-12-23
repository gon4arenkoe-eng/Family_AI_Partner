from apps.voice_runtime.config import VoiceConfig
from apps.voice_runtime.core_bridge import CoreBridge


class FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {"message": "Вижу, что предмет переместили."}


class FakeClient:
    last_payload = None

    def __init__(self, **_kwargs):
        type(self).last_payload = None

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def post(self, _url, *, headers, json):
        type(self).last_payload = json
        type(self).last_headers = headers
        return FakeResponse()


def test_native_voice_attaches_recent_camera_frames(monkeypatch):
    monkeypatch.setattr("apps.voice_runtime.core_bridge.httpx.Client", FakeClient)
    frames = ["Zmlyc3Q=", "c2Vjb25k"]
    bridge = CoreBridge(VoiceConfig(), camera_frames=lambda: frames)

    assert bridge.send_voice("Что изменилось в комнате?") == "Вижу, что предмет переместили."
    assert FakeClient.last_payload["input_mode"] == "voice"
    assert FakeClient.last_payload["camera_frames_base64"] == frames


def test_native_voice_omits_expired_camera_context(monkeypatch):
    monkeypatch.setattr("apps.voice_runtime.core_bridge.httpx.Client", FakeClient)
    bridge = CoreBridge(VoiceConfig(), camera_frames=list)

    bridge.send_voice("Привет")

    assert "camera_frames_base64" not in FakeClient.last_payload
