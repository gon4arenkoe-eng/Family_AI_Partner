from pathlib import Path


def test_browser_does_not_own_voice_pipeline():
    js = Path("app/ui/app.js").read_text(encoding="utf-8")
    assert "speechSynthesis" not in js
    assert "SpeechRecognition" not in js
    assert "webkitSpeechRecognition" not in js
    assert "async function sendChat(" in js


def test_browser_has_no_login_registration_or_password_ui():
    html = Path("app/ui/index.html").read_text(encoding="utf-8")
    js = Path("app/ui/app.js").read_text(encoding="utf-8")
    for marker in ("loginForm", "bootstrapForm", 'type="password"', "setupToken"):
        assert marker not in html
    for marker in ("loginPassword", "bootstrapPassword", "подтвердите пароль"):
        assert marker not in js


def test_native_runtime_has_single_core_route():
    runtime = Path("apps/voice_runtime/runtime.py").read_text(encoding="utf-8")
    assert "_parse_governed_voice_action" not in runtime
    assert "_run_governed_computer_action" not in runtime
    assert "bridge.send_voice" in runtime


def test_silero_does_not_fall_back_to_system_sapi():
    tts = Path("apps/voice_runtime/tts_silero.py").read_text(encoding="utf-8")
    assert "SAPI.SpVoice" not in tts
    assert "torch.hub.load" in tts
    assert "def prepare(" in tts


def test_local_owner_mode_is_explicitly_enabled_only_for_local_compose():
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    settings = Path("app/core/config/settings.py").read_text(encoding="utf-8")
    assert "local_owner_mode: bool = False" in settings
    assert "LOCAL_OWNER_MODE: ${LOCAL_OWNER_MODE:-true}" in compose
