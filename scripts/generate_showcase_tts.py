'''
:brief Generate local TTS audio for showcase recording pages.

:author AI
:date 2026/04/30
:version 1.0.0
:history
    1.0.0 - 2026/04/30
        :brief Initial Piper wav generator for frontend showcase assets
'''
from __future__ import annotations

import argparse
import wave
from pathlib import Path

from piper.voice import PiperVoice


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "zh_CN-huayan-medium"


def synthesize_to_wav(text: str, output_path: Path, model_name: str = DEFAULT_MODEL) -> None:
    '''
    :brief Synthesize text to a mono 16-bit PCM wav file.
    :param text: Text to synthesize.
    :param output_path: Destination wav path.
    :param model_name: Piper model name without extension.
    '''
    model_dir = PROJECT_ROOT / "src" / "model" / "model_piper"
    model_path = model_dir / f"{model_name}.onnx"
    config_path = model_dir / f"{model_name}.onnx.json"
    if not model_path.exists() or not config_path.exists():
        raise FileNotFoundError(f"Piper model files not found: {model_path}, {config_path}")

    voice = PiperVoice.load(model_path, config_path)
    frames = b"".join(chunk.audio_int16_bytes for chunk in voice.synthesize(text))
    if not frames:
        raise RuntimeError("Piper produced empty audio")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(voice.config.sample_rate)
        wav.writeframes(frames)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Piper TTS wav for showcase pages.")
    parser.add_argument("text", help="Text to synthesize")
    parser.add_argument("--output", required=True, type=Path, help="Output wav path")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Piper model name")
    args = parser.parse_args()
    synthesize_to_wav(args.text, args.output, args.model)
    print(args.output)


if __name__ == "__main__":
    main()
