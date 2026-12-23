from pathlib import Path


def test_no_llm_provider_sdk_in_phase1_core():
    forbidden = ["openai", "anthropic", "google.generativeai"]
    core_files = list(Path("app/core").rglob("*.py"))
    text = "\n".join(p.read_text(encoding="utf-8") for p in core_files)
    for token in forbidden:
        assert f"import {token}" not in text
        assert f"from {token}" not in text
