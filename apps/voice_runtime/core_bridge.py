import os

import httpx

from .config import VoiceConfig


class CoreBridge:
    def __init__(self, config: VoiceConfig, camera_frames=None):
        self.config = config
        self.camera_frames = camera_frames

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        token = (self.config.bearer_token or "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        actor_id = getattr(self.config, "actor_id", None) or os.getenv("FAMAI_VOICE_ACTOR_ID")
        if actor_id:
            headers["X-Actor-ID"] = str(actor_id)
        return headers

    def send_voice(self, text):
        url = f"{self.config.api_base.rstrip('/')}/api/v1/app/assistant/message"
        payload = {"message": text, "attachment_ids": [], "input_mode": "voice"}
        frames = self.camera_frames() if self.camera_frames else []
        if frames:
            payload["camera_frames_base64"] = frames
        with httpx.Client(timeout=self.config.request_timeout) as client:
            response = client.post(url, headers=self._headers(), json=payload)
            response.raise_for_status()
            data = response.json()
        answer = data.get("message") or data.get("reply") or data.get("content")
        if not answer:
            raise RuntimeError(f"No assistant message in response: {data!r}")
        return str(answer)

    def health(self):
        try:
            with httpx.Client(timeout=5) as client:
                response = client.get(f"{self.config.api_base.rstrip('/')}/health/ready")
            return response.status_code == 200
        except Exception:
            return False
