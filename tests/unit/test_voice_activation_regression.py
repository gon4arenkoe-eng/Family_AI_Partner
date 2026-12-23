"""Independent acceptance tests maintained by the local validator, not the patch model."""
import ast
from pathlib import Path
import threading
from types import SimpleNamespace
import pytest
from apps.voice_runtime.config import CONFIG
from apps.voice_runtime.wake_gate import WakeGate

@pytest.mark.parametrize("text,accepted,expected", [
    ("Фима, привет", True, "привет"),
    ("FIMA, hello", True, "hello"),
    ("«Фима», привет", True, "привет"),
    ("Фима, Straße", True, "Straße"),
    ("Straße, Фима привет", False, ""),
    ("сюжет фильма", False, ""),
    ("покажи фильмы о космосе", False, ""),
    ("фильма привет", False, ""),
    ("Фиматов", False, ""),
    ("Фима", True, ""),
], ids=["wake_ru","wake_en","quoted_wake","unicode_command","unicode_prefix","ordinary_film","ordinary_films","ambiguous_alias","partial_word","wake_only"])
def test_activation(text, accepted, expected):
    r = WakeGate(CONFIG.wake_words, 45).accept(text, now=100)
    assert (r.accepted, r.text) == (accepted, expected)

def test_followup_before_expiry():
    g = WakeGate(CONFIG.wake_words, 45)
    g.accept("Фима, привет", now=100)
    assert g.accept("привет", now=144).accepted

def test_renewed_session_expiry():
    g = WakeGate(CONFIG.wake_words, 45)
    g.accept("Фима, привет", now=100)
    assert g.accept("привет", now=144).accepted
    assert not g.accept("привет", now=189).accepted

def test_exact_expiry():
    g = WakeGate(CONFIG.wake_words, 45)
    g.accept("Фима, привет", now=100)
    assert not g.accept("привет", now=145).accepted

def test_cancelled_worker_not_played():
    # Use exact runtime methods, with deterministic scheduling and no audio/OS calls.
    tree = ast.parse(Path("apps/voice_runtime/runtime.py").read_bytes())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "FimaVoiceRuntime")
    methods = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in ("interrupt_speech", "_speak_async")]
    class Deferred:
        def __init__(self, target, daemon):
            self.target = target
        def start(self):
            pass
        def is_alive(self):
            return True
    seen = []
    ns = {"threading": SimpleNamespace(Thread=Deferred, Event=threading.Event)}
    exec(compile(ast.Module(body=methods, type_ignores=[]), "<runtime_methods>", "exec"), ns)
    r = SimpleNamespace(tts=SimpleNamespace(stop=lambda: None, speak=lambda text,event: seen.append((text,event))), stop_speech=threading.Event())
    r.interrupt_speech = lambda: ns["interrupt_speech"](r)
    ns["_speak_async"](r, "first")
    first, e1 = r.speech_thread, r.stop_speech
    ns["_speak_async"](r, "second")
    second, e2 = r.speech_thread, r.stop_speech
    first.target()
    second.target()
    assert seen == [("second", e2)]
    assert e1.is_set() and not e2.is_set()
