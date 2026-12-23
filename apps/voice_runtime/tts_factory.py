from .tts_silero import SileroTTS
from .tts_qwen_http import QwenHttpTTS
def create_tts(c):
    e=c.tts_engine.casefold()
    if e=="silero": return SileroTTS(c.silero_voice,c.silero_sample_rate)
    if e=="qwen_http": return QwenHttpTTS(c.qwen_base_url,c.qwen_voice)
    raise ValueError(f"Unsupported TTS engine: {c.tts_engine}")
