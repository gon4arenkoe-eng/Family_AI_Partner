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
    assert "loginForm" in html
    assert "memberSelect" not in html
