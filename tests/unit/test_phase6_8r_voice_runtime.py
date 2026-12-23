from apps.voice_runtime.speech_renderer import render_for_speech
from apps.voice_runtime.vosk_stream import transcript_from_result
from apps.voice_runtime.wake_gate import WakeGate


def test_wake():
    g=WakeGate(session_seconds=45); r=g.accept("Фима, привет",now=100); assert r.accepted and r.awakened and r.text.casefold()=="привет"
def test_followup():
    g=WakeGate(session_seconds=45); g.accept("Фима, привет",now=100); r=g.accept("открой блокнот",now=120); assert r.accepted and not r.awakened
def test_renderer():
    s=render_for_speech("## Ответ\n1. **Блокнот** https://example.com"); assert "##" not in s and "**" not in s and "https://" not in s and "ссылка" in s

def test_vosk_result_extracts_text_and_ignores_malformed_payload():
    assert transcript_from_result('{"text":"фима привет"}') == "фима привет"
    assert transcript_from_result('{"partial":"фима"}') == ""
    assert transcript_from_result("not-json") == ""
