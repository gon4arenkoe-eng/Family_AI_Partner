from pathlib import Path


def test_phase6_8_files_exist():
    required=[
        'apps/device_agent/audit.py','apps/device_agent/requirements.txt','apps/device_agent/install_windows.ps1','apps/device_agent/install_macos.sh',
        'PHASE6_8_GATE.md','PHASE6_8_NOTES.md','verify_phase6_8.ps1'
    ]
    for item in required: assert Path(item).exists(), item

def test_ui_is_phase_6_8():
    html=Path('app/ui/index.html').read_text(encoding='utf-8')
    js=Path('app/ui/app.js').read_text(encoding='utf-8')
    assert 'PHASE 6.8' in html
    # The wake gate, speech rendering and interruption now belong to the native runtime.
    assert 'alwaysListenButton' not in html
    assert 'voiceRuntimeCheck' in html
    runtime=Path('apps/voice_runtime/runtime.py').read_text(encoding='utf-8')
    wake=Path('apps/voice_runtime/wake_gate.py').read_text(encoding='utf-8')
    renderer=Path('apps/voice_runtime/speech_renderer.py').read_text(encoding='utf-8')
    bridge=Path('apps/voice_runtime/core_bridge.py').read_text(encoding='utf-8')
    assert 'class WakeGate:' in wake
    assert 'session_seconds=45' in wake
    assert 'self.gate.accept(text)' in runtime
    assert 'def interrupt_speech(' in runtime
    assert 'def render_for_speech(' in renderer
    assert 'render_for_speech(answer)' in runtime
    assert 'self.bridge.send_voice(wake_result.text)' in runtime
    assert '/api/v1/app/assistant/message' in bridge
    assert '"input_mode": "voice"' in bridge
    assert 'headers["X-Actor-ID"]' in bridge
    assert "runGovernedComputerAction('computer.shell.run'" in js
    assert "/api/v1/devices/actions/plan" in js
    assert "/confirmation" in js
    assert "/execute" in js
