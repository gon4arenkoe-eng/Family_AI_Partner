from app.domains.app_shell.ai_provider import provider_status


def test_provider_status_has_no_secret_value(monkeypatch):
    monkeypatch.setenv("FAMILY_AI_LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("FAMILY_AI_LLM_BASE_URL", "http://example.invalid/v1")
    monkeypatch.setenv("FAMILY_AI_LLM_MODEL", "test-model")
    monkeypatch.setenv("FAMILY_AI_LLM_API_KEY", "super-secret-value")

    result = provider_status()

    assert result["configured"] is True
    assert result["api_key_present"] is True
    assert "super-secret-value" not in str(result)
