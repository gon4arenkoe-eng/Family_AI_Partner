from app.domains.app_shell.ai_provider import provider_status


def test_provider_status_never_exposes_api_key(monkeypatch):
    monkeypatch.setenv("FAMILY_AI_LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("FAMILY_AI_LLM_BASE_URL", "https://example.invalid")
    monkeypatch.setenv("FAMILY_AI_LLM_MODEL", "model-a")
    monkeypatch.setenv("FAMILY_AI_LLM_API_KEY", "super-secret")
    monkeypatch.setenv("FAMILY_AI_LLM_FALLBACK_MODELS", "model-b,model-c")
    data = provider_status()
    assert data["api_key_present"] is True
    assert "super-secret" not in repr(data)
    assert data["fallback_models"] == ["model-b", "model-c"]
