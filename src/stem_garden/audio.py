"""Read, convert and measure audio."""
import io
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

SAMPLE_RATE = 44100   # what the models work at
BARS = 200            # in the waveform
SILENCE = -90.0
FORMATS = {"wav": "FLOAT", "flac": "PCM_24"}  # of the tracks; FLAC is cut above 0 dB
ALMOST_NOTHING = 0.003  # -50 dB: a track quieter than this is drawn flat, not magnified


def convert(source: Path, target: Path, gain: float = 1.0) -> None:
    """Turns any file with audio into a 44.1 kHz stereo float WAV."""
    command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source), "-map", "0:a:0", "-ac", "2", "-ar", str(SAMPLE_RATE),
               "-af", f"volume={gain}:precision=float", "-c:a", "pcm_f32le", "-f", "wav", str(target)]
    try:
        done = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise ValueError("ffmpeg is not installed") from None
    if done.returncode:
        raise ValueError(f"could not read the audio in {source.name}: {done.stderr.strip()[-300:]}")


def read(file: Path, start: int = 0, count: int = -1) -> np.ndarray:
    with sf.SoundFile(file) as f:
        f.seek(min(start, f.frames))
        return f.read(count, dtype="float32", always_2d=True)


def write(file: Path, audio: np.ndarray) -> None:
    sf.write(file, audio, SAMPLE_RATE, FORMATS[file.suffix[1:]])


def decibels(value: float) -> float:
    return max(SILENCE, 20 * float(np.log10(max(value, 1e-9))))


def rms(audio: np.ndarray) -> float:
    return float(np.sqrt(np.mean(audio ** 2))) if len(audio) else 0.0


def measure(audio: np.ndarray) -> dict:
    """Average level in dB and waveform: the RMS of each slice, 0 to 255 in hexadecimal, two digits per bar.

    It is relative to the loudest slice of the same track. With peaks, a compressed song looks like a solid block.
    """
    loudness = np.array([rms(part) for part in np.array_split(audio, BARS)])
    bars = np.round(255 * loudness / max(loudness.max(), ALMOST_NOTHING)).astype(np.uint8)
    return {"level": round(decibels(rms(audio)), 1), "shape": bars.tobytes().hex()}


def flac(audio: np.ndarray) -> bytes:
    packed = io.BytesIO()
    sf.write(packed, np.clip(audio, -1, 1), SAMPLE_RATE, "PCM_16", format="FLAC")
    return packed.getvalue()
