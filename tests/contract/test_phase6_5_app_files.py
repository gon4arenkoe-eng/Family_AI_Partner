from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_usable_app_files_exist():
    required = [
        "app/domains/app_shell/api.py",
        "app/domains/app_shell/service.py",
        "app/ui/index.html",
        "app/ui/styles.css",
        "app/ui/app.js",
        "verify_phase6_5.ps1",
    ]
    for rel in required:
        assert (ROOT / rel).exists(), rel


def test_main_mounts_family_app():
    text = (ROOT / "app/main.py").read_text(encoding="utf-8")
    assert 'app.mount("/app"' in text
    assert 'RedirectResponse(url="/app/")' in text


def test_app_ui_does_not_require_manual_json():
    html = (ROOT / "app/ui/index.html").read_text(encoding="utf-8")
    assert "quickTaskInput" in html
    assert "chatInput" in html
    assert "authGate" in html
    # Phase 6.8R uses the explicitly configured local-owner interface.
    assert "loginForm" not in html
    assert 'type="password"' not in html
    js = (ROOT / "app/ui/app.js").read_text(encoding="utf-8")
    settings = (ROOT / "app/core/config/settings.py").read_text(encoding="utf-8")
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "async function bootAuth(){await startAuthenticatedApp()}" in js
    assert "local_owner_mode: bool = False" in settings
    assert "LOCAL_OWNER_MODE: ${LOCAL_OWNER_MODE:-true}" in compose
    assert "memberSelect" not in html
