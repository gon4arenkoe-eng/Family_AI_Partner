import json
import os
import threading
import time
from pathlib import Path

_lock = threading.Lock()

def audit_path() -> Path:
    raw = os.getenv("FAMAI_DEVICE_AUDIT_PATH", "").strip()
    return Path(raw).expanduser() if raw else (Path.home() / ".famai" / "device-audit.jsonl")

def record(event: dict) -> None:
    payload = {"ts": time.time(), **event}
    path = audit_path(); path.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
