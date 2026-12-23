from pathlib import Path

import pytest

from apps.device_agent.security import PolicyError, full_control_enabled, resolve_path


def test_full_control_is_explicit(monkeypatch,tmp_path):
    monkeypatch.setenv('FAMAI_DEVICE_CONTROL_MODE','scoped')
    monkeypatch.setenv('FAMAI_DEVICE_ALLOWED_ROOTS',str(tmp_path))
    assert resolve_path(str(tmp_path/'a.txt')).parent==tmp_path
    with pytest.raises(PolicyError): resolve_path(str(tmp_path.parent/'outside.txt'))
    monkeypatch.setenv('FAMAI_DEVICE_CONTROL_MODE','full')
    assert full_control_enabled() is True
    assert resolve_path(str(tmp_path.parent/'outside.txt')).name=='outside.txt'

def test_agent_does_not_use_shell_true():
    source=Path('apps/device_agent/platform_adapter.py').read_text(encoding='utf-8')
    assert 'shell=True' not in source
    assert 'require_full_control' in source
    assert 'powershell' in source and '/bin/zsh' in source
