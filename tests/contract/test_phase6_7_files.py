from pathlib import Path

REQUIRED = [
    "app/domains/app_shell/models.py",
    "app/domains/app_shell/device_gateway.py",
    "apps/device_agent/main.py",
    "apps/device_agent/platform_adapter.py",
    "apps/device_agent/security.py",
    "app/migrations/versions/0007_phase6_7_assistant_experience.py",
    "app/ui/app.js",
    "app/ui/index.html",
]


def test_phase6_7_files_exist():
    for path in REQUIRED:
        assert Path(path).is_file(), path


def test_ui_has_voice_files_and_device():
    html = Path("app/ui/index.html").read_text(encoding="utf-8")
    js = Path("app/ui/app.js").read_text(encoding="utf-8")
    assert "voiceSelect" in html
    assert "fileInput" in html
    assert "page-device" in html
    assert "SpeechSynthesisUtterance" in js
    assert "SpeechRecognition" in js or "webkitSpeechRecognition" in js
