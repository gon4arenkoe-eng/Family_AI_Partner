import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .audit import record
from .platform_adapter import (
    clipboard,
    copy_path,
    delete_path,
    keyboard_action,
    launch_app,
    list_files,
    mouse_action,
    move_path,
    open_url,
    read_file,
    run_shell,
    screenshot,
    system_info,
    write_file,
)
from .security import PolicyError
from .signing import (
    ReplayCache,
    SignatureError,
    constant_time_bearer_match,
    verify_signed_request,
)


def _project_env_value(name: str) -> str:
    path = Path(__file__).resolve().parents[2] / ".env"
    if not path.exists():
        return ""
    try:
        for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key.strip() == name:
                return value.strip().strip('"').strip("'")
    except OSError:
        return ""
    return ""


HOST = os.getenv("FAMAI_DEVICE_AGENT_HOST", "127.0.0.1")
PORT = int(os.getenv("FAMAI_DEVICE_AGENT_PORT", "8765"))
TOKEN = os.getenv("FAMAI_DEVICE_AGENT_TOKEN", "") or _project_env_value(
    "FAMAI_DEVICE_AGENT_TOKEN"
)
SIGNING_SECRET = os.getenv("FAMAI_DEVICE_SIGNING_SECRET", "") or _project_env_value(
    "FAMAI_DEVICE_SIGNING_SECRET"
)
SIGNATURE_TTL = int(os.getenv("FAMAI_DEVICE_SIGNATURE_TTL_SECONDS", "60"))
REPLAY_CACHE = ReplayCache(ttl_seconds=SIGNATURE_TTL)


class Handler(BaseHTTPRequestHandler):
    server_version = "FamAIDeviceAgent/0.3"

    def _send(self, code: int, payload: dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _auth(self) -> bool:
        if not TOKEN:
            self._send(503, {"error": "agent token is not configured"})
            return False
        if not constant_time_bearer_match(self.headers.get("Authorization"), TOKEN):
            self._send(401, {"error": "unauthorized"})
            return False
        return True

    def _body_bytes(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 20_000_000:
            raise RuntimeError("request too large")
        return self.rfile.read(length) if length else b""

    @staticmethod
    def _json_body(raw: bytes) -> dict:
        payload = json.loads(raw.decode("utf-8") if raw else "{}")
        if not isinstance(payload, dict):
            raise TypeError("JSON object required")
        return payload

    def _signed_identity(self, raw_body: bytes) -> tuple[str, str]:
        return verify_signed_request(
            SIGNING_SECRET,
            method=self.command,
            path=self.path,
            headers=self.headers,
            body=raw_body,
            replay_cache=REPLAY_CACHE,
            ttl_seconds=SIGNATURE_TTL,
        )

    def do_GET(self) -> None:
        if not self._auth():
            return
        actor = "service"
        action_ref = self.path
        try:
            if self.path == "/health":
                self._send(200, {"status": "ok", **system_info()})
                return
            if self.path == "/v1/system":
                self._send(200, system_info())
                return
            if self.path == "/v1/screen":
                actor, action_ref = self._signed_identity(b"")
                result = screenshot()
                record(
                    {
                        "actor": actor,
                        "action_ref": action_ref,
                        "action": "screen.capture",
                        "ok": True,
                    }
                )
                self._send(200, result)
                return
            self._send(404, {"error": "not found"})
        except (PolicyError, PermissionError, SignatureError) as exc:
            record(
                {
                    "actor": actor,
                    "action_ref": action_ref,
                    "action": self.path,
                    "ok": False,
                    "error": str(exc),
                }
            )
            self._send(403, {"error": str(exc)})
        except Exception as exc:  # noqa: BLE001 - HTTP boundary isolates device failures.
            record(
                {
                    "actor": actor,
                    "action_ref": action_ref,
                    "action": self.path,
                    "ok": False,
                    "error": str(exc) or exc.__class__.__name__,
                }
            )
            self._send(500, {"error": str(exc) or exc.__class__.__name__})

    def do_POST(self) -> None:
        if not self._auth():
            return
        actor = "unauthenticated"
        action_ref = self.path
        try:
            raw = self._body_bytes()
            actor, action_ref = self._signed_identity(raw)
            body = self._json_body(raw)
            path = self.path

            if path == "/v1/files/list":
                result = list_files(str(body.get("path", "")))
            elif path == "/v1/files/read":
                result = read_file(str(body.get("path", "")))
            elif path == "/v1/files/write":
                result = write_file(
                    str(body.get("path", "")),
                    str(body.get("content", "")),
                    True,
                )
            elif path == "/v1/files/delete":
                result = delete_path(str(body.get("path", "")), True)
            elif path == "/v1/files/move":
                result = move_path(
                    str(body.get("source", "")),
                    str(body.get("destination", "")),
                    True,
                )
            elif path == "/v1/files/copy":
                result = copy_path(
                    str(body.get("source", "")),
                    str(body.get("destination", "")),
                    True,
                )
            elif path == "/v1/shell":
                result = run_shell(
                    str(body.get("command", "")),
                    True,
                    int(body.get("timeout", 60)),
                    body.get("cwd"),
                )
            elif path == "/v1/apps/launch":
                result = launch_app(
                    str(body.get("target", "")),
                    body.get("args") or [],
                    True,
                )
            elif path == "/v1/browser/open":
                result = open_url(str(body.get("url", "")), True)
            elif path == "/v1/mouse":
                result = mouse_action(
                    str(body.get("action", "")),
                    body.get("x"),
                    body.get("y"),
                    str(body.get("button", "left")),
                    int(body.get("scroll", 0)),
                    True,
                )
            elif path == "/v1/keyboard":
                result = keyboard_action(body.get("text"), body.get("keys"), True)
            elif path == "/v1/clipboard":
                result = clipboard(
                    str(body.get("action", "read")),
                    body.get("text"),
                    True,
                )
            else:
                self._send(404, {"error": "not found"})
                return

            record(
                {
                    "actor": actor,
                    "action_ref": action_ref,
                    "action": path,
                    "ok": True,
                }
            )
            self._send(200, result)
        except (PolicyError, PermissionError, SignatureError) as exc:
            record(
                {
                    "actor": actor,
                    "action_ref": action_ref,
                    "action": self.path,
                    "ok": False,
                    "error": str(exc),
                }
            )
            self._send(403, {"error": str(exc)})
        except (FileNotFoundError, NotADirectoryError) as exc:
            self._send(404, {"error": str(exc)})
        except (ValueError, TypeError) as exc:
            self._send(400, {"error": str(exc)})
        except Exception as exc:  # noqa: BLE001 - HTTP boundary isolates device failures.
            record(
                {
                    "actor": actor,
                    "action_ref": action_ref,
                    "action": self.path,
                    "ok": False,
                    "error": str(exc) or exc.__class__.__name__,
                }
            )
            self._send(500, {"error": str(exc) or exc.__class__.__name__})

    def log_message(self, fmt: str, *args) -> None:
        print(f"[FamAI Device Agent] {self.address_string()} {fmt % args}")


def main() -> None:
    if not TOKEN:
        raise SystemExit("FAMAI_DEVICE_AGENT_TOKEN must be set")
    if len(SIGNING_SECRET) < 32:
        raise SystemExit("FAMAI_DEVICE_SIGNING_SECRET must be set to at least 32 characters")
    info = system_info()
    print(f"FamAI Device Agent listening on http://{HOST}:{PORT}")
    print(f"Control mode: {info['control_mode']}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
