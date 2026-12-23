import os
from pathlib import Path


class PolicyError(RuntimeError):
    pass


def full_control_enabled() -> bool:
    return os.getenv("FAMAI_DEVICE_CONTROL_MODE", "scoped").strip().lower() == "full"


def allowed_roots() -> list[Path]:
    if full_control_enabled():
        # Full mode intentionally allows the OS account's entire visible filesystem.
        # OS ACLs remain the ultimate boundary; the agent does not bypass them.
        return []
    raw = os.getenv("FAMAI_DEVICE_ALLOWED_ROOTS", "").strip()
    if raw:
        return [Path(item).expanduser().resolve() for item in raw.split(os.pathsep) if item.strip()]
    home = Path.home()
    return [(home / "Desktop").resolve(), (home / "Documents").resolve(), (home / "Downloads").resolve()]


def resolve_path(path_text: str) -> Path:
    if not path_text.strip():
        raise PolicyError("path is required")
    path = Path(path_text).expanduser().resolve()
    if full_control_enabled():
        return path
    for root in allowed_roots():
        try:
            path.relative_to(root)
            return path
        except ValueError:
            continue
    raise PolicyError("path is outside configured allowed roots")


# Backwards-compatible name used by the Phase 6.7 public tests and integrations.
resolve_allowed = resolve_path


def require_full_control() -> None:
    if not full_control_enabled():
        raise PolicyError("full computer control is disabled on this device")


def require_approval(value: bool) -> None:
    if value is not True:
        raise PolicyError("explicit approval is required")
