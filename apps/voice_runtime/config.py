from dataclasses import dataclass
import os
from pathlib import Path


def _default_vosk_model_path() -> str:
    root = Path(os.getenv("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    return str(root / "FamAI" / "models" / "vosk-model-small-ru-0.22")


@dataclass(frozen=True)
class VoiceConfig:
    api_base: str = os.getenv("FAMAI_API_BASE", "http://127.0.0.1:8000")
    bearer_token: str = os.getenv("FAMAI_VOICE_BEARER_TOKEN", "")
    language: str = os.getenv("FAMAI_VOICE_LANGUAGE", "ru")
    wake_words: tuple[str, ...] = ("фима", "фила", "фильма", "фильмы о", "fima")
    session_seconds: int = int(os.getenv("FAMAI_VOICE_SESSION_SECONDS", "45"))
    stt_engine: str = os.getenv("FAMAI_STT_ENGINE", "auto").casefold()
    stt_model: str = os.getenv("FAMAI_STT_MODEL", "small")
    vosk_model_path: str = os.getenv("FAMAI_VOSK_MODEL_PATH", _default_vosk_model_path())
    input_device_index: int | None = (
        int(os.environ["FAMAI_INPUT_DEVICE_INDEX"])
        if os.getenv("FAMAI_INPUT_DEVICE_INDEX")
        else None
    )
    input_sample_rate: int = int(os.getenv("FAMAI_INPUT_SAMPLE_RATE", "16000"))
    tts_engine: str = os.getenv("FAMAI_TTS_ENGINE", "silero")
    silero_voice: str = os.getenv("FAMAI_SILERO_VOICE", "eugene")
    silero_sample_rate: int = int(os.getenv("FAMAI_SILERO_SAMPLE_RATE", "48000"))
    qwen_base_url: str = os.getenv("FAMAI_QWEN_TTS_BASE_URL", "http://127.0.0.1:8890")
    qwen_voice: str = os.getenv("FAMAI_QWEN_TTS_VOICE", "Ryan")
    request_timeout: float = float(os.getenv("FAMAI_VOICE_API_TIMEOUT", "150"))


CONFIG = VoiceConfig()
