import asyncio
import base64

import pytest

from app.domains.app_shell import service
from app.domains.app_shell.api import AssistantMessage, CameraObservationRequest
from app.domains.app_shell.service import camera_image_parts


def encoded_frame(payload: bytes = b"jpeg-frame") -> str:
    return base64.b64encode(payload).decode("ascii")


def test_video_context_builds_ordered_multimodal_parts():
    parts = camera_image_parts([encoded_frame(b"first"), encoded_frame(b"second")])

    assert [part["type"] for part in parts] == ["text", "image_url", "text", "image_url"]
    assert parts[0]["text"].startswith("Кадр 1")
    assert parts[2]["text"].startswith("Кадр 2")


def test_video_context_rejects_more_than_five_frames():
    with pytest.raises(ValueError, match="at most 5"):
        camera_image_parts([encoded_frame()] * 6)


def test_assistant_request_accepts_at_most_five_bounded_video_frames():
    request = AssistantMessage(message="Что меняется в кадре?", camera_frames_base64=[encoded_frame()] * 5)
    assert len(request.camera_frames_base64) == 5
    with pytest.raises(ValueError):
        AssistantMessage(message="Что меняется?", camera_frames_base64=[encoded_frame()] * 6)


def test_live_observation_request_is_bounded():
    request = CameraObservationRequest(camera_image_base64=encoded_frame())
    assert request.prompt
    with pytest.raises(ValueError):
        CameraObservationRequest(prompt="", camera_image_base64=encoded_frame())


def test_video_context_rejects_invalid_base64_and_oversized_frame():
    with pytest.raises(ValueError, match="invalid camera image"):
        camera_image_parts(["not base64!"])
    with pytest.raises(ValueError, match="size limit"):
        camera_image_parts([encoded_frame(b"x" * 2_000_001)])


def test_video_context_rejects_oversized_combined_payload():
    frame = encoded_frame(b"x" * 800_000)

    with pytest.raises(ValueError, match="size limit"):
        camera_image_parts([frame] * 4)


def test_live_camera_observation_uses_vision_and_does_not_require_chat_storage(monkeypatch):
    captured = {}

    async def fake_complete(messages, *, requires_vision=False):
        captured["messages"] = messages
        captured["requires_vision"] = requires_vision
        return "На столе появился предмет.", "vision-model"

    monkeypatch.setattr(service, "complete", fake_complete)
    result = asyncio.run(service.observe_camera_frame("Что изменилось?", encoded_frame()))

    assert result == {"message": "На столе появился предмет.", "used_model": "vision-model"}
    assert captured["requires_vision"] is True
    assert "Что изменилось?" in captured["messages"][1]["content"][0]["text"]
    assert captured["messages"][1]["content"][1]["type"] == "image_url"
