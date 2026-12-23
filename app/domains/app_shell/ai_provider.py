import os
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class AIProviderConfig:
    provider: str
    base_url: str
    model: str
    vision_model: str | None
    fallback_models: tuple[str, ...]
    api_key: str | None
    timeout_seconds: float
    retries: int


def get_ai_provider_config() -> AIProviderConfig:
    fallbacks = tuple(
        item.strip()
        for item in os.getenv("FAMILY_AI_LLM_FALLBACK_MODELS", "").split(",")
        if item.strip()
    )
    return AIProviderConfig(
        provider=os.getenv("FAMILY_AI_LLM_PROVIDER", "").strip().lower(),
        base_url=os.getenv("FAMILY_AI_LLM_BASE_URL", "").strip(),
        model=os.getenv("FAMILY_AI_LLM_MODEL", "").strip(),
        vision_model=os.getenv("FAMILY_AI_VISION_MODEL", "").strip() or None,
        fallback_models=fallbacks,
        api_key=os.getenv("FAMILY_AI_LLM_API_KEY") or None,
        timeout_seconds=float(os.getenv("FAMILY_AI_LLM_TIMEOUT", "120")),
        retries=max(0, int(os.getenv("FAMILY_AI_LLM_RETRIES", "1"))),
    )


def provider_status() -> dict:
    cfg = get_ai_provider_config()
    configured = bool(cfg.provider and cfg.base_url and cfg.model)
    return {
        "configured": configured,
        "provider": cfg.provider or None,
        "base_url": cfg.base_url or None,
        "model": cfg.model or None,
        "vision_model": cfg.vision_model,
        "vision_configured": bool(cfg.vision_model),
        "fallback_models": list(cfg.fallback_models),
        "api_key_present": bool(cfg.api_key),
        "timeout_seconds": cfg.timeout_seconds,
        "retries": cfg.retries,
    }


def _message_from_response(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return response.text[:500].strip()
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            return str(error.get("message") or error)
        if error:
            return str(error)
        if payload.get("detail"):
            return str(payload["detail"])
    return response.text[:500].strip()


async def _openai_compatible(messages: list[dict[str, Any]], model: str, cfg: AIProviderConfig) -> str:
    url = f"{cfg.base_url.rstrip('/')}/chat/completions"
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if cfg.api_key:
        headers["Authorization"] = f"Bearer {cfg.api_key}"

    async with httpx.AsyncClient(timeout=cfg.timeout_seconds) as client:
        response = await client.post(
            url,
            headers=headers,
            json={
                "model": model,
                "messages": messages,
                "temperature": 0.35,
            },
        )
    if response.is_error:
        detail = _message_from_response(response)
        raise RuntimeError(f"{response.status_code} {detail or response.reason_phrase}".strip())
    data = response.json()
    content = data["choices"][0]["message"]["content"]
    if not content:
        raise RuntimeError("provider returned an empty answer")
    return str(content).strip()


def _ollama_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for message in messages:
        content = message.get("content")
        if not isinstance(content, list):
            converted.append(message)
            continue
        text_parts: list[str] = []
        images: list[str] = []
        for part in content:
            if part.get("type") == "text":
                text_parts.append(str(part.get("text", "")))
            elif part.get("type") == "image_url":
                url = str(part.get("image_url", {}).get("url", ""))
                if url.startswith("data:") and ";base64," in url:
                    images.append(url.split(";base64,", 1)[1])
        converted.append({"role": message["role"], "content": "\n".join(text_parts), **({"images": images} if images else {})})
    return converted


async def _ollama(messages: list[dict[str, Any]], model: str, cfg: AIProviderConfig) -> str:
    url = f"{cfg.base_url.rstrip('/')}/api/chat"
    async with httpx.AsyncClient(timeout=cfg.timeout_seconds) as client:
        response = await client.post(
            url,
            json={"model": model, "messages": _ollama_messages(messages), "stream": False},
        )
    if response.is_error:
        detail = _message_from_response(response)
        raise RuntimeError(f"{response.status_code} {detail or response.reason_phrase}".strip())
    data = response.json()
    content = data["message"]["content"]
    if not content:
        raise RuntimeError("provider returned an empty answer")
    return str(content).strip()


async def complete(messages: list[dict[str, Any]], *, requires_vision: bool = False) -> tuple[str, str]:
    cfg = get_ai_provider_config()
    if not (cfg.provider and cfg.base_url and cfg.model):
        raise RuntimeError("AI provider is not configured")

    if requires_vision and not cfg.vision_model:
        raise RuntimeError("Модель для анализа изображений не настроена (FAMILY_AI_VISION_MODEL).")
    model = cfg.vision_model if requires_vision else cfg.model
    models = (model,) + (() if requires_vision else cfg.fallback_models)
    last_error: Exception | None = None

    for model in models:
        for _attempt in range(cfg.retries + 1):
            try:
                if cfg.provider == "openai_compatible":
                    return await _openai_compatible(messages, model, cfg), model
                if cfg.provider == "ollama":
                    return await _ollama(messages, model, cfg), model
                raise RuntimeError(f"Unsupported AI provider: {cfg.provider}")
            except (httpx.TimeoutException, httpx.NetworkError, RuntimeError) as exc:
                last_error = exc

    if isinstance(last_error, httpx.TimeoutException):
        message = f"timeout after {cfg.timeout_seconds:g}s"
    elif isinstance(last_error, httpx.NetworkError):
        message = f"network error: {last_error.__class__.__name__}"
    else:
        message = str(last_error or "AI provider failed")
    raise RuntimeError(message) from last_error
