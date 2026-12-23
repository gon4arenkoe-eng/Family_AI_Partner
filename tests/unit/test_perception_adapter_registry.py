import pytest

from app.domains.perception.adapters.registry import get_adapter


def test_computer_agent_adapter_uses_compose_application_environment(monkeypatch):
    monkeypatch.setenv("FAMILY_AI_DEVICE_AGENT_URL", "http://host.docker.internal:8765")
    monkeypatch.setenv("FAMILY_AI_DEVICE_AGENT_TOKEN", "unit-test-token")
    monkeypatch.delenv("FAMAI_DEVICE_AGENT_URL", raising=False)
    monkeypatch.delenv("FAMAI_DEVICE_AGENT_TOKEN", raising=False)

    adapter = get_adapter("computer_agent")

    assert adapter.base_url == "http://host.docker.internal:8765"
    assert adapter.token == "unit-test-token"


def test_computer_agent_adapter_requires_both_compose_settings(monkeypatch):
    monkeypatch.delenv("FAMILY_AI_DEVICE_AGENT_URL", raising=False)
    monkeypatch.delenv("FAMILY_AI_DEVICE_AGENT_TOKEN", raising=False)

    with pytest.raises(ValueError, match="not configured"):
        get_adapter("computer_agent")
