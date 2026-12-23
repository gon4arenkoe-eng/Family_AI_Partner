import importlib.util
import os
import signal
import threading
from pathlib import Path

from .camera_buffer import CameraBufferServer, CameraFrameBuffer
from .config import CONFIG
from .core_bridge import CoreBridge
from .speech_renderer import render_for_speech
from .tts_factory import create_tts
from .wake_gate import WakeGate


class FimaVoiceRuntime:
    def __init__(self):
        self.cfg = CONFIG
        self.camera_frames = CameraFrameBuffer()
        self.stt_ready = threading.Event()
        self.tts_ready = False
        self.camera_server = CameraBufferServer(
            self.camera_frames,
            health_provider=self.health_snapshot,
            speaker=lambda text: self._speak_async(render_for_speech(text)),
        )
        self.bridge = CoreBridge(
            self.cfg,
            camera_frames=self.camera_frames.snapshot,
        )
        self.gate = WakeGate(
            self.cfg.wake_words,
            self.cfg.session_seconds,
        )
        self.tts = create_tts(self.cfg)
        self.stop_all = threading.Event()
        self.stop_speech = threading.Event()
        self.speech_thread = None

    def health_snapshot(self):
        ready = self.tts_ready and self.stt_ready.is_set()
        return {
            "status": "ok" if ready else "starting",
            "service": "fima-native-voice",
            "tts_ready": self.tts_ready,
            "stt_ready": self.stt_ready.is_set(),
            "stt_engine": self.cfg.stt_engine,
            "tts_engine": self.cfg.tts_engine,
        }

    def mark_stt_ready(self):
        self.stt_ready.set()
        print("[FIMA] STT=READY", flush=True)

    def interrupt_speech(self):
        self.stop_speech.set()
        try:
            self.tts.stop()
        except Exception:
            pass

    def _speak_async(self, text):
        self.interrupt_speech()
        stop_event = threading.Event()
        self.stop_speech = stop_event

        def work():
            try:
                if stop_event.is_set():
                    return
                self.tts.speak(text, stop_event)
            except Exception as exc:
                print(
                    f"[FIMA][TTS][ERROR] {exc}",
                    flush=True,
                )

        self.speech_thread = threading.Thread(
            target=work,
            daemon=True,
        )
        self.speech_thread.start()

    def _on_recording_start(self):
        if self.speech_thread and self.speech_thread.is_alive():
            self.interrupt_speech()

    def handle_transcript(self, text):
        text = (text or "").strip()
        if not text:
            return

        print(f"[YOU] {text!r}", flush=True)
        wake_result = self.gate.accept(text)
        if not wake_result.accepted:
            return

        if wake_result.awakened and not wake_result.text:
            self._speak_async("Да?")
            return

        if self.speech_thread and self.speech_thread.is_alive():
            self.interrupt_speech()

        try:
            # Single canonical path for both conversation and computer commands.
            # /assistant/message routes explicit actions through Governance ->
            # Action Layer -> Device Agent -> verification.
            answer = self.bridge.send_voice(wake_result.text)
            self._speak_async(render_for_speech(answer))
            print("[FIMA] RESPONSE=PASS", flush=True)
        except Exception as exc:
            print(f"[FIMA][CORE][ERROR] {exc}", flush=True)
            self._speak_async(
                "Не получилось выполнить запрос. Подробность записана в журнале Фимы."
            )

    def _run_realtimestt(self):
        from RealtimeSTT import AudioToTextRecorder

        recorder_options = {
            "model": self.cfg.stt_model,
            "language": self.cfg.language,
            "input_device_index":
                self.cfg.input_device_index,
            "sample_rate":
                self.cfg.input_sample_rate,
            "spinner": False,
            "enable_realtime_transcription": False,
            "on_recording_start":
                self._on_recording_start,
        }

        with AudioToTextRecorder(
            **recorder_options
        ) as recorder:
            self.mark_stt_ready()
            while not self.stop_all.is_set():
                self.handle_transcript(
                    recorder.text()
                )

    def run(self):
        if not self.bridge.health():
            print(
                f"[FIMA] Core not ready: "
                f"{self.cfg.api_base}"
            )
            return 2

        prepare_tts = getattr(self.tts, "prepare", None)
        if callable(prepare_tts):
            print("[FIMA] Loading neural TTS...", flush=True)
            prepare_tts()
            self.tts_ready = True
            print("[FIMA] TTS=READY", flush=True)
        else:
            self.tts_ready = True

        self.camera_server.start()

        host, port = self.camera_server.address

        print(
            "[FIMA] Local camera bridge "
            f"ready at http://{host}:{port}",
            flush=True,
        )

        print(
            "[FIMA] Native runtime started. "
            "Wake word: Фима. Ctrl+C to stop.",
            flush=True,
        )

        try:
            backend = self.cfg.stt_engine

            if backend == "auto":
                backend = (
                    "vosk"
                    if importlib.util.find_spec("vosk")
                    and Path(
                        self.cfg.vosk_model_path
                    ).is_dir()
                    else "realtimestt"
                )

            print(
                f"[FIMA] STT engine: {backend}",
                flush=True,
            )

            if backend == "vosk":
                from .vosk_stream import run_vosk
                run_vosk(self)

            elif backend == "realtimestt":
                self._run_realtimestt()

            else:
                raise ValueError(
                    "Unsupported "
                    f"FAMAI_STT_ENGINE: {backend}"
                )

            return 0

        finally:
            self.stt_ready.clear()
            self.camera_server.stop()

    def stop(self):
        self.stop_all.set()
        self.interrupt_speech()


def main():
    runtime = FimaVoiceRuntime()

    signal.signal(
        signal.SIGINT,
        lambda *_: runtime.stop(),
    )

    signal.signal(
        signal.SIGTERM,
        lambda *_: runtime.stop(),
    )

    return runtime.run()


if __name__ == "__main__":
    raise SystemExit(main())