import asyncio

import pytest

from app.domains.app_shell.ai_provider import _ollama_messages, complete, provider_status


def test_ollama_conversation_translates_image_parts_to_native_images_field():
    source = [
        {"role": "system", "content": "system"},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "Что на фото?"},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,YWJj"}},
            ],
        },
    ]

    result = _ollama_messages(source)

    assert result[0] == source[0]
    assert result[1] == {"role": "user", "content": "Что на фото?", "images": ["YWJj"]}


def test_ollama_video_context_preserves_frame_order_and_labels():
    result = _ollama_messages([{
        "role": "user",
        "content": [
            {"type": "text", "text": "Опиши видео."},
            {"type": "text", "text": "Кадр 1 из недавнего видеопотока, по порядку."},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,Zmlyc3Q="}},
            {"type": "text", "text": "Кадр 2 из недавнего видеопотока, по порядку."},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,c2Vjb25k"}},
        ],
    }])

    assert result[0]["images"] == ["Zmlyc3Q=", "c2Vjb25k"]
    assert "Кадр 1" in result[0]["content"]
    assert "Кадр 2" in result[0]["content"]


def test_vision_model_is_reported_without_exposing_credentials(monkeypatch):
    monkeypatch.setenv("FAMILY_AI_LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("FAMILY_AI_LLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("FAMILY_AI_LLM_MODEL", "text-model")
    monkeypatch.setenv("FAMILY_AI_VISION_MODEL", "vision-model")
    monkeypatch.setenv("FAMILY_AI_LLM_API_KEY", "test-secret")

    status = provider_status()

    assert status["vision_configured"] is True
    assert status["vision_model"] == "vision-model"
    assert "test-secret" not in str(status)


def test_vision_request_fails_closed_without_configured_vision_model(monkeypatch):
    monkeypatch.setenv("FAMILY_AI_LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("FAMILY_AI_LLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("FAMILY_AI_LLM_MODEL", "text-model")
    monkeypatch.delenv("FAMILY_AI_VISION_MODEL", raising=False)

    with pytest.raises(RuntimeError, match="FAMILY_AI_VISION_MODEL"):
        asyncio.run(complete([], requires_vision=True))
