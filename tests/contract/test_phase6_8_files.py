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
    assert 'alwaysListenButton' in html
    assert 'normalizeForSpeech' in js
    assert 'wakeMatch' in js
    assert "runGovernedComputerAction('computer.shell.run'" in js
    assert "/api/v1/devices/actions/plan" in js
