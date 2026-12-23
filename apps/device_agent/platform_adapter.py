import base64
import getpass
import os
import platform
import shutil
import socket
import subprocess
import tempfile
import time
import webbrowser
from pathlib import Path

from .security import allowed_roots, full_control_enabled, require_approval, require_full_control, resolve_path

MAX_READ_BYTES = 16 * 1024 * 1024
MAX_LIST_ITEMS = 2000


def _run(cmd, *, timeout=30, cwd=None):
    completed = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd, shell=False)
    return {
        "returncode": completed.returncode,
        "stdout": completed.stdout[-100000:],
        "stderr": completed.stderr[-30000:],
    }


def system_info() -> dict:
    return {
        "platform": platform.system(),
        "platform_release": platform.release(),
        "machine": platform.machine(),
        "hostname": socket.gethostname(),
        "user": getpass.getuser(),
        "python": platform.python_version(),
        "control_mode": "full" if full_control_enabled() else "scoped",
        "allowed_roots": [str(p) for p in allowed_roots()],
        "capabilities": [
            "filesystem", "shell", "apps", "browser", "screen", "mouse", "keyboard", "clipboard"
        ],
    }


def list_files(path_text: str) -> dict:
    path = resolve_path(path_text)
    if not path.exists(): raise FileNotFoundError(str(path))
    if not path.is_dir(): raise NotADirectoryError(str(path))
    items = []
    for item in sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:MAX_LIST_ITEMS]:
        try:
            stat = item.stat()
            items.append({"name": item.name, "path": str(item), "is_dir": item.is_dir(), "size_bytes": stat.st_size})
        except OSError:
            continue
    return {"path": str(path), "items": items}


def read_file(path_text: str) -> dict:
    path = resolve_path(path_text)
    if not path.is_file(): raise FileNotFoundError(str(path))
    size = path.stat().st_size
    if size > MAX_READ_BYTES: raise RuntimeError("file exceeds 16 MiB read limit")
    raw = path.read_bytes()
    try:
        content = raw.decode("utf-8")
        encoding = "utf-8"
    except UnicodeDecodeError:
        content = base64.b64encode(raw).decode("ascii")
        encoding = "base64"
    return {"path": str(path), "size_bytes": size, "encoding": encoding, "content": content}


def write_file(path_text: str, content: str, approved: bool) -> dict:
    require_full_control(); require_approval(approved)
    path = resolve_path(path_text); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"path": str(path), "size_bytes": path.stat().st_size, "status": "written"}


def delete_path(path_text: str, approved: bool) -> dict:
    require_full_control(); require_approval(approved)
    path = resolve_path(path_text)
    if path.is_dir(): shutil.rmtree(path)
    elif path.exists(): path.unlink()
    else: raise FileNotFoundError(str(path))
    return {"path": str(path), "status": "deleted"}


def move_path(source: str, destination: str, approved: bool) -> dict:
    require_full_control(); require_approval(approved)
    src, dst = resolve_path(source), resolve_path(destination)
    dst.parent.mkdir(parents=True, exist_ok=True)
    result = shutil.move(str(src), str(dst))
    return {"source": str(src), "destination": str(result), "status": "moved"}


def copy_path(source: str, destination: str, approved: bool) -> dict:
    require_full_control(); require_approval(approved)
    src, dst = resolve_path(source), resolve_path(destination)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir(): shutil.copytree(src, dst, dirs_exist_ok=True)
    else: shutil.copy2(src, dst)
    return {"source": str(src), "destination": str(dst), "status": "copied"}


def run_shell(command: str, approved: bool, timeout: int = 60, cwd: str | None = None) -> dict:
    require_full_control(); require_approval(approved)
    if not command.strip(): raise ValueError("command is required")
    timeout = max(1, min(int(timeout), 600))
    workdir = str(resolve_path(cwd)) if cwd else None
    system = platform.system().lower()
    if system == "windows":
        cmd = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", command]
    elif system == "darwin":
        cmd = ["/bin/zsh", "-lc", command]
    else:
        cmd = ["/bin/bash", "-lc", command]
    result = _run(cmd, timeout=timeout, cwd=workdir)
    result.update({"command": command, "cwd": workdir, "platform": system})
    return result


def launch_app(target: str, args: list[str] | None, approved: bool) -> dict:
    require_full_control(); require_approval(approved)
    if not target.strip(): raise ValueError("target is required")
    args = [str(x) for x in (args or [])][:32]
    system = platform.system().lower()
    if system == "windows":
        subprocess.Popen([target, *args], shell=False)
    elif system == "darwin":
        subprocess.Popen(["open", "-a", target, "--args", *args], shell=False)
    else:
        subprocess.Popen([target, *args], shell=False)
    return {"target": target, "args": args, "status": "launched"}


def open_url(url: str, approved: bool) -> dict:
    require_full_control(); require_approval(approved)
    if not url.lower().startswith(("http://", "https://")): raise ValueError("only http/https URLs are allowed")
    ok = webbrowser.open(url, new=2)
    return {"url": url, "opened": bool(ok)}


def _pyautogui():
    try:
        import pyautogui
        pyautogui.FAILSAFE = True
        return pyautogui
    except Exception as exc:
        raise RuntimeError("pyautogui is required for screen/mouse/keyboard control; run device-agent installer") from exc


def screenshot() -> dict:
    require_full_control()
    gui = _pyautogui()
    image = gui.screenshot()
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        path = tmp.name
    try:
        image.save(path, format="PNG")
        raw = Path(path).read_bytes()
    finally:
        try: os.unlink(path)
        except OSError: pass
    return {"media_type": "image/png", "content_base64": base64.b64encode(raw).decode("ascii"), "size_bytes": len(raw)}


def mouse_action(action: str, x: int | None, y: int | None, button: str, scroll: int, approved: bool) -> dict:
    require_full_control(); require_approval(approved); gui = _pyautogui()
    if action == "move": gui.moveTo(int(x), int(y), duration=.15)
    elif action == "click": gui.click(x=None if x is None else int(x), y=None if y is None else int(y), button=button)
    elif action == "double_click": gui.doubleClick(x=None if x is None else int(x), y=None if y is None else int(y), button=button)
    elif action == "scroll": gui.scroll(int(scroll))
    else: raise ValueError("unsupported mouse action")
    return {"action": action, "x": x, "y": y, "button": button, "scroll": scroll, "status": "done"}


def keyboard_action(text: str | None, keys: list[str] | None, approved: bool) -> dict:
    require_full_control(); require_approval(approved); gui = _pyautogui()
    if text is not None: gui.write(text, interval=.01)
    elif keys:
        if len(keys) == 1: gui.press(keys[0])
        else: gui.hotkey(*keys)
    else: raise ValueError("text or keys required")
    return {"status": "done", "text_length": len(text or ""), "keys": keys or []}


def clipboard(action: str, text: str | None, approved: bool) -> dict:
    require_full_control()
    try:
        import pyperclip
    except Exception as exc:
        raise RuntimeError("pyperclip is required; run device-agent installer") from exc
    if action == "read": return {"text": pyperclip.paste()}
    if action == "write":
        require_approval(approved); pyperclip.copy(text or ""); return {"status": "written", "length": len(text or "")}
    raise ValueError("unsupported clipboard action")
