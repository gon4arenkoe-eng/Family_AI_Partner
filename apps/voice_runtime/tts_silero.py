from __future__ import annotations

from threading import Event, Lock

import numpy as np
import sounddevice as sd


class SileroTTS:
    def __init__(self, voice="eugene", sample_rate=48000):
        self.voice = voice
        self.sample_rate = int(sample_rate)
        self.lock = Lock()
        self._torch_model = None

    def _load_model(self):
        if self._torch_model is None:
            import torch

            # Use a verified local Silero bundle. Never download silently during
            # startup or health checks; provisioning is a separate, bounded step.
            from pathlib import Path

            repo = Path(torch.hub.get_dir()) / "snakers4_silero-models_master"
            weights = repo / "src" / "silero" / "model" / "v5_5_ru.pt"
            if not (repo / "hubconf.py").is_file() or not (repo / "models.yml").is_file():
                raise RuntimeError(f"SILERO_SOURCE_CACHE_MISSING: {repo}")
            if not weights.is_file() or weights.stat().st_size < 20 * 1024 * 1024:
                raise RuntimeError(
                    f"SILERO_WEIGHTS_MISSING: {weights}. "
                    "Official URL: https://models.silero.ai/models/tts/ru/v5_5_ru.pt"
                )
            self._torch_model, _ = torch.hub.load(
                repo_or_dir=str(repo),
                model="silero_tts",
                language="ru",
                speaker="v5_5_ru",
                source="local",
            )
        return self._torch_model

    def prepare(self):
        """Load the neural model before the runtime reports itself ready."""
        self._load_model()
        return self

    def speak(self, text, stop_event: Event):
        text = (text or "").strip()
        if not text:
            return
        audio = self._load_model().apply_tts(
            text=text,
            speaker=self.voice,
            sample_rate=self.sample_rate,
        )
        samples = np.asarray(audio, dtype=np.float32)
        if stop_event.is_set():
            return
        with self.lock:
            sd.play(samples, self.sample_rate, blocking=False)
            while sd.get_stream().active:
                if stop_event.wait(0.03):
                    sd.stop()
                    return

    def stop(self):
        sd.stop()
