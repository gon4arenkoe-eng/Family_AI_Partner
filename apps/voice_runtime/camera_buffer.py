"""Short-lived loopback camera bridge for native voice requests."""

import base64
import binascii
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Iterable


MAX_FRAMES = 5
MAX_FRAME_BYTES = 1_000_000
MAX_TOTAL_BYTES = 3_000_000
MAX_REQUEST_BYTES = 4_200_000


class CameraFrameBuffer:
    def __init__(self):
        self._lock = threading.Lock()
        self._frames: list[str] = []
        self._updated_at = 0.0

    @staticmethod
    def _validate(frames: Iterable[str]) -> list[str]:
        values = list(frames)
        if len(values) > MAX_FRAMES:
            raise ValueError("at most 5 camera frames are accepted")
        total = 0
        for value in values:
            if not isinstance(value, str) or not value:
                raise ValueError("camera frames must be non-empty base64 strings")
            try:
                decoded = base64.b64decode(value, validate=True)
            except (binascii.Error, ValueError) as exc:
                raise ValueError("camera frame is not valid base64") from exc
            total += len(decoded)
            if len(decoded) > MAX_FRAME_BYTES or total > MAX_TOTAL_BYTES:
                raise ValueError("camera frame buffer exceeds its size limit")
        return values

    def replace(self, frames: Iterable[str]) -> None:
        values = self._validate(frames)
        with self._lock:
            self._frames = values
            self._updated_at = time.monotonic() if values else 0.0

    def snapshot(self, *, max_age_seconds: float = 12.0) -> list[str]:
        with self._lock:
            if not self._frames or time.monotonic() - self._updated_at > max_age_seconds:
                return []
            return list(self._frames)

    def clear(self) -> None:
        with self._lock:
            self._frames = []
            self._updated_at = 0.0


class CameraBufferServer:
    """Accept camera frames only from the local FamAI web UI origin."""

    def __init__(
        self,
        buffer: CameraFrameBuffer,
        *,
        host: str = "127.0.0.1",
        port: int = 8766,
        allowed_origins: Iterable[str] = (
            "http://127.0.0.1:8000",
            "http://localhost:8000",
        ),
        health_provider: Callable[[], dict] | None = None,
        speaker: Callable[[str], None] | None = None,
    ):
        self.buffer = buffer
        self.allowed_origins = frozenset(allowed_origins)
        self.health_provider = health_provider
        self.speaker = speaker
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def _json(self, status: int, payload: dict, origin: str | None = None):
                raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                if origin in owner.allowed_origins:
                    self.send_header("Access-Control-Allow-Origin", origin)
                    self.send_header("Vary", "Origin")
                self.end_headers()
                self.wfile.write(raw)

            def _origin(self) -> str | None:
                origin = self.headers.get("Origin")
                return origin if origin in owner.allowed_origins else None

            def _discard_request_body(self) -> None:
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    return
                if 0 < length <= MAX_REQUEST_BYTES:
                    self.rfile.read(length)

            def do_OPTIONS(self):
                origin = self._origin()
                if origin is None:
                    return self._json(403, {"error": "origin is not allowed"})
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "POST, DELETE, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Access-Control-Max-Age", "600")
                self.send_header("Vary", "Origin")
                self.end_headers()

            def do_GET(self):
                origin = self._origin()
                if self.path != "/health":
                    return self._json(404, {"error": "not found"}, origin)
                payload = {"status": "ok", "service": "fima-native-voice"}
                if owner.health_provider is not None:
                    try:
                        supplied = owner.health_provider()
                    except Exception:
                        supplied = {"status": "starting"}
                    if isinstance(supplied, dict):
                        payload.update(supplied)
                return self._json(200, payload, origin)

            def do_POST(self):
                origin = self._origin()
                if origin is None:
                    self._discard_request_body()
                    return self._json(403, {"error": "origin is not allowed"})
                if self.path not in {"/v1/camera/frames", "/v1/tts/speak"}:
                    return self._json(404, {"error": "not found"}, origin)
                if self.path == "/v1/tts/speak" and owner.speaker is None:
                    return self._json(503, {"error": "native TTS is not configured"}, origin)
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if length <= 0 or length > MAX_REQUEST_BYTES:
                        raise ValueError("request size is outside the allowed range")
                    payload = json.loads(self.rfile.read(length).decode("utf-8"))
                    if not isinstance(payload, dict):
                        raise ValueError("a JSON object is required")
                    if self.path == "/v1/tts/speak":
                        text = payload.get("text")
                        if not isinstance(text, str) or not text.strip() or len(text) > 2000:
                            raise ValueError("text must be between 1 and 2000 characters")
                        ready = owner.health_provider() if owner.health_provider else {}
                        if not ready.get("tts_ready", False):
                            return self._json(503, {"error": "TTS is loading"}, origin)
                        owner.speaker(text.strip())
                        return self._json(202, {"accepted": True, "engine": ready.get("tts_engine")}, origin)
                    if not isinstance(payload.get("frames"), list):
                        raise ValueError("frames array is required")
                    owner.buffer.replace(payload["frames"])
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                    return self._json(422, {"error": str(exc)}, origin)
                self._json(200, {"accepted": len(payload["frames"])}, origin)

            def do_DELETE(self):
                origin = self._origin()
                if origin is None:
                    self._discard_request_body()
                    return self._json(403, {"error": "origin is not allowed"})
                if self.path != "/v1/camera/frames":
                    return self._json(404, {"error": "not found"}, origin)
                owner.buffer.clear()
                self._json(200, {"cleared": True}, origin)

            def log_message(self, *_args):
                return

        self._server = ThreadingHTTPServer((host, port), Handler)
        self._thread: threading.Thread | None = None

    @property
    def address(self) -> tuple[str, int]:
        host, port = self._server.server_address[:2]
        return str(host), int(port)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.buffer.clear()
        if self._thread and self._thread.is_alive():
            self._server.shutdown()
            self._thread.join(timeout=2)
        self._server.server_close()
