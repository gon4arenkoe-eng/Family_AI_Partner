from pathlib import Path


def test_files():
    for x in ["apps/voice_runtime/runtime.py","apps/voice_runtime/core_bridge.py","apps/voice_runtime/tts_silero.py","apps/voice_runtime/tts_qwen_http.py","verify_phase6_8r.ps1"]: assert Path(x).exists(),x
def test_no_browser_voice_in_native_runtime():
    t="\n".join(p.read_text(encoding="utf-8") for p in Path("apps/voice_runtime").glob("*.py")); assert "speechSynthesis" not in t and "webkitSpeechRecognition" not in t
def test_core_boundary():
    t = Path("apps/voice_runtime/core_bridge.py").read_text(encoding="utf-8")
    assert "/api/v1/app/assistant/message" in t
    assert '"input_mode": "voice"' in t
    assert "X-Actor-ID" in t
