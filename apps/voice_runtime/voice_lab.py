from pathlib import Path
import argparse
import os
import tempfile

VOICES = ("aidar", "eugene", "baya", "kseniya", "xenia")
TEXT = "Привет. Я Фима. Я рядом и готов помочь. Можем поговорить или вместе что-нибудь сделать на компьютере."


def generate_windows_sapi(text: str, out: Path) -> None:
    import win32com.client

    sapi = win32com.client.Dispatch("SAPI.SpVoice")
    available = {v.GetDescription().lower(): v for v in sapi.GetVoices()}

    for voice in VOICES:
        description = f"{voice} (russian)"
        token = available.get(description)
        if token is None:
            raise RuntimeError(f"SAPI voice not found: {description}")

        path = out / f"fima_silero_{voice}.wav"
        stream = win32com.client.Dispatch("SAPI.SpFileStream")
        stream.Open(str(path.resolve()), 3, False)
        sapi.AudioOutputStream = stream
        sapi.Voice = token
        sapi.Rate = 0
        sapi.Volume = 100
        sapi.Speak(text)
        stream.Close()
        print(path)


def generate_torch(text: str, out: Path) -> None:
    import numpy as np
    import soundfile as sf
    import torch

    model, _ = torch.hub.load(
        "snakers4/silero-models",
        "silero_tts",
        language="ru",
        speaker="v5_5_ru",
        trust_repo=True,
    )
    for voice in VOICES:
        audio = model.apply_tts(text=text, speaker=voice, sample_rate=48000)
        path = out / f"fima_silero_{voice}.wav"
        sf.write(path, np.asarray(audio, dtype=np.float32), 48000)
        print(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="voice_samples")
    parser.add_argument("--text", default=TEXT)
    args = parser.parse_args()

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)

    if os.name == "nt":
        generate_windows_sapi(args.text, out)
    else:
        generate_torch(args.text, out)


if __name__ == "__main__":
    main()
