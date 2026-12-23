import base64

import httpx
import pytest

from apps.voice_runtime import camera_buffer
from apps.voice_runtime.camera_buffer import CameraBufferServer, CameraFrameBuffer


def frame(value: bytes = b"frame") -> str:
    return base64.b64encode(value).decode("ascii")


def test_frame_buffer_keeps_a_bounded_ordered_snapshot_and_clears():
    buffer = CameraFrameBuffer()
    buffer.replace([frame(b"one"), frame(b"two")])

    assert buffer.snapshot() == [frame(b"one"), frame(b"two")]
    buffer.clear()
    assert buffer.snapshot() == []


def test_frame_buffer_expires_old_frames(monkeypatch):
    clock = [10.0]
    monkeypatch.setattr(camera_buffer.time, "monotonic", lambda: clock[0])
    buffer = CameraFrameBuffer()
    buffer.replace([frame()])
    clock[0] = 23.0

    assert buffer.snapshot(max_age_seconds=12) == []


@pytest.mark.parametrize(
    "frames",
    [
        ["bad base64!"],
        [frame(b"x" * 1_000_001)],
        [frame()] * 6,
    ],
)
def test_frame_buffer_rejects_invalid_or_oversized_input(frames):
    with pytest.raises(ValueError):
        CameraFrameBuffer().replace(frames)


def test_loopback_bridge_accepts_only_the_local_app_origin():
    buffer = CameraFrameBuffer()
    server = CameraBufferServer(buffer, host="127.0.0.1", port=0)
    server.start()
    try:
        host, port = server.address
        url = f"http://{host}:{port}/v1/camera/frames"
        accepted = httpx.post(
            url,
            headers={"Origin": "http://127.0.0.1:8000"},
            json={"frames": [frame(b"first"), frame(b"second")]},
            timeout=3,
        )
        rejected = httpx.post(
            url,
            headers={"Origin": "https://untrusted.example"},
            json={"frames": [frame()]},
            timeout=3,
        )

        assert accepted.status_code == 200
        assert accepted.headers["access-control-allow-origin"] == "http://127.0.0.1:8000"
        assert buffer.snapshot() == [frame(b"first"), frame(b"second")]
        assert rejected.status_code == 403
        assert "access-control-allow-origin" not in rejected.headers
    finally:
        server.stop()
