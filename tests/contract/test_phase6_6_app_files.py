from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_phase6_6_files_exist():
    required = [
        "app/domains/app_shell/ai_provider.py",
        "app/domains/app_shell/api.py",
        "app/domains/app_shell/service.py",
        "app/ui/index.html",
        "app/ui/app.js",
        "verify_phase6_6.ps1",
    ]
    for rel in required:
        assert (ROOT / rel).exists(), rel


def test_ui_has_profile_and_ai_status():
    html = (ROOT / "app/ui/index.html").read_text(encoding="utf-8")
    assert "displayNameInput" in html
    assert "providerDetails" in html
    assert "Разговорный AI" in html
