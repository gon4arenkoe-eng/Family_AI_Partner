from __future__ import annotations

import re
from pathlib import Path


def patch_main() -> None:
    path = Path("app/main.py")
    text = path.read_text(encoding="utf-8")
    import_line = "from app.domains.autonomy.api import router as autonomy_router"
    include_line = "app.include_router(autonomy_router)"

    if import_line not in text:
        domain_imports = list(re.finditer(r"^from app\.domains\..+$", text, flags=re.M))
        if domain_imports:
            pos = domain_imports[-1].end()
            text = text[:pos] + "\n" + import_line + text[pos:]
        else:
            marker = re.search(r"^app\s*=\s*FastAPI", text, flags=re.M)
            if not marker:
                raise RuntimeError("Cannot locate FastAPI app creation")
            text = text[:marker.start()] + import_line + "\n\n" + text[marker.start():]

    if include_line not in text:
        includes = list(re.finditer(r"^app\.include_router\(.+\)$", text, flags=re.M))
        if includes:
            pos = includes[-1].end()
            text = text[:pos] + "\n" + include_line + text[pos:]
        else:
            marker = re.search(r"^app\s*=\s*FastAPI\([^\n]*\)\s*$", text, flags=re.M)
            if not marker:
                raise RuntimeError("Cannot locate include_router anchor")
            pos = marker.end()
            text = text[:pos] + "\n" + include_line + text[pos:]

    path.write_text(text, encoding="utf-8", newline="\n")


def verify_down_revision() -> None:
    migration = Path("app/migrations/versions/0012_phase11_autonomy.py")
    text = migration.read_text(encoding="utf-8")
    phase10_files = sorted(Path("app/migrations/versions").glob("*phase10*.py"))
    if not phase10_files:
        raise RuntimeError("Phase 10 migration not found")
    previous = phase10_files[-1].read_text(encoding="utf-8")
    match = re.search(r'^revision\s*=\s*["\']([^"\']+)["\']', previous, flags=re.M)
    if not match:
        raise RuntimeError("Cannot read Phase 10 revision")
    head = match.group(1)
    text = re.sub(
        r'^down_revision\s*=\s*["\'][^"\']+["\']',
        f'down_revision = "{head}"',
        text,
        flags=re.M,
    )
    text = re.sub(r"^Revises:\s*.+$", f"Revises: {head}", text, flags=re.M)
    migration.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    patch_main()
    verify_down_revision()
    print("PHASE11_INSTALL=PASS")


if __name__ == "__main__":
    main()
