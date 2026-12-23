"""Low-memory, on-device Russian speech recognition using Vosk."""

import json
import os
import queue
import threading


def transcript_from_result(payload: str) -> str:
    try:
        result = json.loads(payload)
    except (json.JSONDecodeError, TypeError):
        return ""
    value = result.get("text") if isinstance(result, dict) else ""
    return value.strip() if isinstance(value, str) else ""


def run_vosk(runtime) -> None:
    import sounddevice as sd
    from vosk import KaldiRecognizer, Model, SetLogLevel

    model_path = runtime.cfg.vosk_model_path
    sample_rate = runtime.cfg.input_sample_rate
    # Keep Vosk's loader diagnostics in the autostart log; malformed paths and
    # low-memory failures otherwise collapse to the same generic exception.
    SetLogLevel(0)
    print(f"[FIMA] Loading local Vosk model from {model_path}", flush=True)
    try:
        model = Model(model_path)
    except Exception as exc:
        try:
            model_files = os.listdir(model_path)
            acoustic_model = os.path.join(model_path, "am", "final.mdl")
            acoustic_size = os.path.getsize(acoustic_model) if os.path.isfile(acoustic_model) else None
        except OSError as path_error:
            model_files = []
            acoustic_size = None
            print(f"[FIMA][STT][ERROR] Cannot inspect model directory: {path_error}", flush=True)
        print(
            f"[FIMA][STT][ERROR] Vosk model load failed ({exc!r}); "
            f"directory_entries={model_files[:8]!r}, acoustic_model_bytes={acoustic_size!r}",
            flush=True,
        )
        raise
    recognizer = KaldiRecognizer(model, sample_rate)
    audio_queue: queue.Queue[bytes] = queue.Queue(maxsize=24)

    def on_audio(indata, _frames, _time, status):
        if status:
            print(f"[FIMA][MIC] {status}", flush=True)
        block = bytes(indata)
        try:
            audio_queue.put_nowait(block)
        except queue.Full:
            try:
                audio_queue.get_nowait()
            except queue.Empty:
                pass
            try:
                audio_queue.put_nowait(block)
            except queue.Full:
                pass

    interrupted = False
    print("[FIMA] Local microphone ready; audio stays on this computer.", flush=True)
    with sd.RawInputStream(
        device=runtime.cfg.input_device_index,
        samplerate=sample_rate,
        blocksize=8000,
        dtype="int16",
        channels=1,
        callback=on_audio,
    ):
        runtime.mark_stt_ready()
        while not runtime.stop_all.is_set():
            try:
                audio = audio_queue.get(timeout=0.25)
            except queue.Empty:
                continue
            if recognizer.AcceptWaveform(audio):
                transcript = transcript_from_result(recognizer.Result())
                interrupted = False
                runtime.handle_transcript(transcript)
                continue
            raw_partial = recognizer.PartialResult()
            try:
                partial = str(json.loads(raw_partial).get('partial') or '').strip()
            except (json.JSONDecodeError, TypeError, ValueError):
                partial = ''
            speaking = runtime.speech_thread and runtime.speech_thread.is_alive()
            if speaking and partial and not interrupted:
                words = set(partial.casefold().split())
                if words.intersection({'стоп', 'подожди'}):
                    print('[FIMA] BARGE_IN=PASS', flush=True)
                    runtime.interrupt_speech()
                    recognizer.Reset()
                    interrupted = True
