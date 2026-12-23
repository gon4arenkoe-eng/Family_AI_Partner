from __future__ import annotations

import secrets
from pathlib import Path


ENV_PATH = Path(".env")
EXAMPLE_PATH = Path(".env.example")


def read_env() -> tuple[list[str], dict[str, str]]:
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8-sig").splitlines()
    elif EXAMPLE_PATH.exists():
        lines = EXAMPLE_PATH.read_text(encoding="utf-8-sig").splitlines()
    else:
        lines = []
    values: dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return lines, values


def set_value(lines: list[str], key: str, value: str) -> None:
    prefix = f"{key}="
    for index, line in enumerate(lines):
        if line.startswith(prefix):
            lines[index] = prefix + value
            return
    lines.append(prefix + value)


def secret_value(values: dict[str, str], key: str, *, bytes_count: int = 36) -> str:
    current = values.get(key, "").strip()
    return current or secrets.token_urlsafe(bytes_count)


def main() -> None:
    lines, values = read_env()

    generated = {
        "AUTH_BOOTSTRAP_TOKEN": secret_value(values, "AUTH_BOOTSTRAP_TOKEN"),
        "AUTH_JWT_SECRET": secret_value(values, "AUTH_JWT_SECRET", bytes_count=48),
        "INTERNAL_API_KEY": secret_value(values, "INTERNAL_API_KEY", bytes_count=48),
        "FAMAI_DEVICE_SIGNING_SECRET": secret_value(
            values,
            "FAMAI_DEVICE_SIGNING_SECRET",
            bytes_count=48,
        ),
    }

    for key, value in generated.items():
        set_value(lines, key, value)

    # Security defaults are intentionally forced for the real local family app.
    set_value(lines, "ALLOW_LEGACY_ACTOR_HEADER", "false")
    set_value(lines, "AUTH_COOKIE_SECURE", values.get("AUTH_COOKIE_SECURE", "false") or "false")
    set_value(lines, "AUTH_SESSION_TTL_HOURS", values.get("AUTH_SESSION_TTL_HOURS", "24") or "24")
    set_value(
        lines,
        "AUTH_ENROLLMENT_TTL_MINUTES",
        values.get("AUTH_ENROLLMENT_TTL_MINUTES", "15") or "15",
    )
    set_value(
        lines,
        "ACTION_CONFIRMATION_TTL_SECONDS",
        values.get("ACTION_CONFIRMATION_TTL_SECONDS", "90") or "90",
    )
    set_value(
        lines,
        "FAMAI_DEVICE_SIGNATURE_TTL_SECONDS",
        values.get("FAMAI_DEVICE_SIGNATURE_TTL_SECONDS", "60") or "60",
    )

    ENV_PATH.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8", newline="\n")

    print("PHASE2R_INSTALL=PASS")
    print(f"PHASE2R_BOOTSTRAP_TOKEN={generated['AUTH_BOOTSTRAP_TOKEN']}")
    print("Keep the bootstrap token private. It becomes unusable after the first owner credential is created.")
    print("LEGACY_X_ACTOR_ID=DISABLED")


if __name__ == "__main__":
    main()
