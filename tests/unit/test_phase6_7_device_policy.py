import pytest

from apps.device_agent.security import PolicyError, resolve_allowed


def test_device_policy_allows_inside_root(monkeypatch, tmp_path):
    root = tmp_path / "allowed"
    root.mkdir()
    monkeypatch.setenv("FAMAI_DEVICE_ALLOWED_ROOTS", str(root))
    assert resolve_allowed(str(root / "file.txt")) == (root / "file.txt").resolve()


def test_device_policy_blocks_outside_root(monkeypatch, tmp_path):
    root = tmp_path / "allowed"
    root.mkdir()
    other = tmp_path / "private.txt"
    monkeypatch.setenv("FAMAI_DEVICE_ALLOWED_ROOTS", str(root))
    with pytest.raises(PolicyError):
        resolve_allowed(str(other))
